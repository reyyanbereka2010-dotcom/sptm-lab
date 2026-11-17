# Analysis-tooling bugs and live targeting of the hidden surface — 2026-11-10

Target: `MiPhone` / `iPhone14,6` / A15 / iOS 27.0.1 / build `24A446`.
Helper `com.sptm-lab.SPBYHelper2` (`VTDraw.app`), uid 501, SSH via iproxy 2224.

This pass continues the "find bugs in the tooling, then drive the surface those
bugs hid" thread. It is a mix of read-only static work (the scanner fix) and
live, non-destructive IOKit probing (`IOServiceOpen`, `IOConnectCall*` with
bounded/zeroed inputs). No malformed-kernel state, no credential change, no
deliberate crash, no heap spray.

## Method

REA's MCP tools are not registered in this session, so the static side used the
lab's own toolchain (`lab/kc/*.py`, capstone 5.0.7 via `venv`, and `llvm-objdump`
as an independent decoder). The live side used the in-app IOKit harness
(`probe`, `svcscan`, `ioscensus`, `selsweep`, `iomap`) over SSH.

## 1. Tooling bugs found, fixed, and measured

### 1.1 `openable_idxstore.py` — store set omitted the entire SVE/SME family (fixed)

`STORE_MNEMONICS` was a hand list: `str/strb/strh/stur/sturb/sturh/stp/stnp` +
`st1/2/3/4` + ordered/atomic. It silently omitted `st1b/st1h/st1w/st1d/st1q`,
`st2w`, `st4b/st4w`, `stnt1b/stnt1d`, the SME `za` array stores, `stzg/st2g`,
`stsmin/stsmax`.

An independent decode with `llvm-objdump` (clang-assembled `.o`, not capstone)
confirmed the encodings are genuine, e.g.:

```
st1b   {za0h.b[w13, 1]}, p0, [x0, x16]
st2w   { z31.s, z0.s }, p2, [x7, x15, lsl #2]
stnt1b { z19.b }, p1, [x26, x6]
stnt1d { z24.d }, p1, [x29, x3, lsl #3]
```

Measured ~301 register-indexed SVE/SME store sites in the app-openable kexts
(`AppleM2ScalerCSCDriver`, `AppleMobileDispH14P-DCP`). Fixed by deciding store
membership on the `st` prefix (`is_store()`), so the list cannot fall behind the
ISA again.

**Measured impact: 0 new rows.** `lab/kc/idxstore_sve_delta.py` reruns the
scanner's own reachability with the fixed prefix test and with the historical
explicit set: *fixed rows 497, old rows 497, new rows 0.* The SVE/SME stores do
exist in the kexts but in no function the scanner reaches. A real false-negative
in the tool, inert for this target — reported as such, not as a find.

### 1.2 `svcscan` — wrong enumerator + `cap` parsed from any numeric arg (fixed)

`cmdSvcScan` walked the registry with
`IORegistryEntryCreateIterator(root, "IOService", kIORegistryIterateRecursively)`
and reported 180 nodes / 55 classes / 1 openable — never seeing `IOSurfaceRoot`,
`AppleCLCD2`, `AGXAcceleratorG14P` or `H1xANELoadBalancer`, all of which are
app-openable. Its retry guard `while scanned < 100` never fired (the truncated
walk still exceeded 100), so an under-count was reported as complete.

Separately, `cap = args.compactMap { Int($0) }.first ?? 20000` means *any* bare
number on the command line becomes the node cap. Driving the census through
`spby_remote.py run "svcscan all" 180` passes `180` to the device, so the "180
node" figure was partly self-inflicted.

Fix: enumerate with `IOServiceMatching("IOService")` +
`IOServiceGetMatchingServices` (the same plane-wide call `ioscensus` uses),
snapshot the owned ports, then open after the walk. After the fix `svcscan all`
reports **1081 nodes, 312 unique classes, 20 openable classes** — agreeing with
`ioscensus`.

### 1.3 `ioscensus` — open/release during iteration (hardened; no observed truncation)

`cmdIOSCensus` called `IOServiceOpen`/`IOServiceClose` and `IOObjectRelease` while
the matching-services iterator was still descending. Publishing a user-client
object mid-walk is the documented way to invalidate such an iterator. Fixed to
snapshot the ports first, finish iterating, then open/release each port.

**Honest result: the count did not change.** The walk was 1081 instances before
and after the snapshot fix, at both a 20 s and a 120 s budget. So the
iterator-invalidation hazard is real but did **not** truncate this walk — the
earlier "ioscensus truncates at 1081" reading is not supported. The snapshot
change is correctness hardening, not a bug fix with a measured effect here.

### 1.4 `probe NAME TYPE` — the type argument was ignored (fixed)

The help documents `probe NAME TYPE` (hex or decimal), but only the
`-didevice`/`-mjpeg` branches parsed a trailing number; the plain path always
opened **type 0** and treated the number as a second service *name*:

```
probe — IOKit reachability from this container (task 0x203, open type 0 ...)
  H1xANELoadBalancer  svc=0x4293 open=0xe00002c7(Unsupported) close=n/a
  1                   svc=0 (no instance matched)          <-- "1" was the type
```

This is the root cause of the earlier "ANE/AGX gated" conclusion: those clients
open only at type 1, and a type-0 probe reports `kIOReturnUnsupported`. Fixed by
honouring the trailing numeric as the open type. After the fix:

```
probe H1xANELoadBalancer 1  -> open=0x0(success)
probe H1xANELoadBalancer 0  -> open=0xe00002c7(Unsupported)
probe AGXAcceleratorG14P 1  -> open=0x0(success)
```

### 1.5 Open-type sweep truncated at 0..3 in `ioscensus` and `selsweep` (fixed)

`ioscensus` and `selsweep` both opened with `for t in 0...3`, while `svcscan`
already used `0..<8`. Any client reachable only at type 4..7 was therefore
invisible to two of the three tools (reported as `cannot open (t0..t3)`).
`ioscensus` widened to `0...7`; `selsweep` gained a `type=UInt32` selector and
now falls back over `0...7`.

### 1.6 Minor: `selsweep` client-class lookup always fails

`selsweep` derives the client class with `IOObjectGetClass(conn, …)` on the
*connection handle*. `IOObjectGetClass` wants a registry object, not a
connection, so every line reads `client=?-536870206` (`0xE00002C2`,
kIOReturnBadArgument). Cosmetic; the correct call is
`IORegistryEntryFromIOConnection`/`IOConnectGetService`. Not patched this pass.

## 2. Corrections to prior claims

- **"`ioscensus` provably misses `IOMobileFramebuffer`"** — wrong. `IOMobileFramebuffer`
  is a registry *instance name*; `reg IOMobileFramebuffer` reports
  `class=AppleCLCD2`, and `ioscensus` lists `AppleCLCD2 open types: 0..7`. The
  name-based `probe IOMobileFramebuffer` also succeeds (`open=0x0`). Nothing was
  missed there. (`iomap IOMobileFramebuffer` printing `kr=0xe00002c2` on every
  line is the `IOConnectMapMemory64` result, not the open — the open succeeded
  and the service simply exposes no mappable memory type.)
- **"`svcscan` truncates at 180"** — the 180 was largely the trailing `180` arg
  being parsed as `cap`. The enumerator itself was also wrong (see 1.2); both
  are fixed.
- **"`ioscensus` truncates at 1081"** — not reproduced; 1081 is stable across
  budgets and across the snapshot fix.

## 3. Live reachability after the fixes

```
svcscan all   : 1081 nodes, 312 unique classes, 20 openable classes
ioscensus 60  : 1075 instances, 20 openable classes, 49 (class,type) pairs
                (was 32 pairs under the old t0..t3 sweep)
```

The extra 17 (class,type) pairs are the type 4..7 clients of `AppleCLCD2`,
`AppleJPEGDriver`, `AppleKeyStore`, `AppleM2ScalerCSCDriver`, plus
`H1xANELoadBalancer` at type 4.

Every live-openable class maps to a kext already present in
`lab/kc/openable_audit.py:OPENABLE_KEXTS` (20 classes -> 21 declared kexts, no
live class unmapped). **No app-openable kext escaped the scanner's target set**;
the static reachability universe was correctly bounded.

Responsive-selector map (`ioscensus sweep`, 20 classes, 7680 calls) — non-
`BadArgument` counts: `AppleM2ScalerCSCDriver` 314, `AppleKeyStore` 169,
`AppleCLCD2` 29, `IOSurfaceRoot` 6, `AGXAcceleratorG14P` 4, `AppleJPEGDriver` 3,
`H1xANELoadBalancer` 2, the temperature/HID/SPU family 3 each. Raw output:
`results/toolfix_live_ioscensus_sweep_2026-11-10.txt`.

## 4. Live targeting of the previously-invisible type-4 clients

The point of 1.5 is that client *type* selects a different `newUserClient`
subclass. Driving the newly-visible type-4 clients and diffing against type 0:

| service | type 0 vs type 4 |
|---|---|
| `AppleJPEGDriver` | identical (10/10 shapes reached) |
| `AppleM2ScalerCSCDriver` | identical (1/1 reached) |
| `H1xANELoadBalancer` | identical (type 1 vs type 4; 7/36 reached, same codes) |
| `AppleCLCD2` | **one divergence** |

`AppleCLCD2` divergence (evidence: `toolfix_live_appleclcd2_type0_2026-11-10.txt`
vs `..._type4_...txt`, pattern 2 = all-ones):

```
sel 6   si=3 st=0 so=0 sos=0
  type 0 -> 0xe00002e3      (rejected)
  type 4 -> 0x00000000      (accepted)
```

So the type-4 client has an acceptance path for `sel 6` (3 scalar args) that the
type-0 client rejects. That is a genuine behavioral divergence on a surface the
0..3-only tooling could not reach.

**What this is and is not.** It is an observation that a reachable (class,type)
the tooling hid accepts input its sibling rejects. It is **not** a demonstrated
vulnerability: there is no crash, no out-of-bounds evidence, no controlled
write, and no kernel read. Establishing a bug requires the `sel 6` handler's
static bound check (AppleMobileDispH14P-DCP) plus a corruption/crash oracle;
neither was produced this pass. Recorded as a lead, not a finding.

## 5. Safety / oracle status

- 0 kernel panic reports (`idevicecrashreport -k`, 206 files pulled; 0 with
  `panic`), no new `VTDraw` crash (newest VTDraw crash is 2026-11-09).
- Identity unchanged throughout: `uid=501(mobile) euid=501(mobile) gid=501(mobile)`.
- No kernel memory corruption, no controlled kernel write, no kernel read, no
  uid 0, no jailbreak observed.

## 6. Files

New:
- `lab/kc/idxstore_coverage_probe.py` (B1 handler-attribution + B2 missed-mnemonic measurement)
- `lab/kc/idxstore_sve_delta.py` (old-vs-fixed reachable-row delta: 0)
- `results/tooling_bugs_and_live_targeting_2026-11-10.md` (this file)
- `results/toolfix_live_svcscan_2026-11-10.txt`
- `results/toolfix_live_ioscensus_sweep_2026-11-10.txt`
- `results/toolfix_live_appleclcd2_type0_2026-11-10.txt`
- `results/toolfix_live_appleclcd2_type4_2026-11-10.txt`

Edited (`JBApp/SSHServer.swift`): `cmdProbe` trailing-type, `cmdSvcScan`
matching-services snapshot, `cmdIOSCensus` snapshot + t0..t7, `cmdSelSweep`
`type=` + t0..t7. Edited (`lab/kc/openable_idxstore.py`): `is_store()` prefix
test. All uncommitted.

## 7. Open leads

1. Static-bound the `AppleCLCD2` `sel 6` handler (AppleMobileDispH14P-DCP) for
   the type-4 client; decide whether the 3-scalar path is bounded.
2. The type-4..7 divergence was only checked against each service's modeled
   shapes. A per-type shape set (the type-4 client may have its own
   `IOExternalMethodDispatch` table) was not generated; `gen_svc_sweep.py` keys
   by kext, not by (kext, type).
3. Fix the `selsweep` `IOObjectGetClass(conn,…)` misuse so client classes are
   attributable.
