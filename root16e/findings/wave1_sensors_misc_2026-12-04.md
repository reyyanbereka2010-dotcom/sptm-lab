/**
 * [INPUT]: flat target `kernelcache.release.iPhone17,5` build 23E254
 *          (iPhone17,5 / t8140 / arm64e); diff sides 23F77 (iOS 26.5) and
 *          24A446 (27.0.1, same model); `com.apple.driver.*` fileset entries;
 *          the shared dispatch2022 dispatcher (stride 0x28, `+0x0c`=0xffffffff
 *          means variable struct-in) and the classic `IOExternalMethod` table
 *          (stride 0x18); tooling `kext_func_diff.py`, `kext_semdiff.py`,
 *          `uc23_table.py`, capstone 5; `/tmp/bdguard_23F77.json` +
 *          `/tmp/guardfilter.py` (whole-kext store-guard sweep) and
 *          `findings/whole_kext_guard_and_const_delta_2026-12-03.md`.
 * [OUTPUT]: for the six app-openable sensor/misc services
 *           (AHSTemperatureReporter, AppleARMPMUPowerSensor,
 *           AppleARMPMUTempSensor, AppleEmbeddedNVMeTemperatureSensor,
 *           AppleSPUVD6287, H1xANELoadBalancer) — the owning kext, the
 *           external-method table and its per-selector structure sizes, the
 *           input-derived index/length/pointer trace, and the 23E254→23F77 /
 *           23E254→24A446 deltas; the triage of the untriaged AppleProxDriver
 *           (0x90e3cf0 / 0x90e4424) and ApplePMGR validate-store rows; and the
 *           census + classification of the 32 new-in-23F77 store+cmp+branch
 *           rows. Verdict: no caller-controlled write destination or length.
 * [POS]: wave-1 host-only extension of
 *        `findings/app_openable_uc_copy_audit_2026-12-03.md` and
 *        `findings/wave1_hid_spu_2026-12-04.md` to the sensor/temperature/NVMe/
 *        ANE subset. Static only; adds a scoping record, not a primitive.
 */

# Wave 1 — sensor / misc app-openable external-method surface, `23E254`

Target: `kernelcache.release.iPhone17,5`, build `23E254` (iOS 26.4.1),
iPhone17,5 / t8140 / arm64e. Diff sides: `23F77` (iOS 26.5) and `24A446`
(iOS 27.0.1), same model. Method: host-only capstone disassembly plus the
existing `kext_semdiff` / `bounddelta_sweep` artifacts. `[O]` = observed in the
named build; `[I]` = inferred. All addresses are KASLR-slide-relative static
VAs. Standing campaign verdict unchanged: `kread backend: NONE`,
`kwrite backend: NONE`.

Base constant for chained fixups: `KB = 0xffff_fff0_0700_4000`;
`target_va = KB + (word & 0xffffffff)`.

## 0. Services and owning kexts `[O]`

Class-string search over the fileset plus `findings/data/dev_svcscan_all.txt`
(openable list, 18 classes):

| service (openable) | types | owning kext |
| --- | --- | --- |
| `AHSTemperatureReporter` | `[2]` | `com.apple.driver.AppleHapticsSupportLEAP` |
| `AppleARMPMUPowerSensor` | `[2]` | `com.apple.driver.AppleEmbeddedTempSensor` |
| `AppleARMPMUTempSensor` | `[2]` | `com.apple.driver.AppleEmbeddedTempSensor` |
| `AppleEmbeddedNVMeTemperatureSensor` | `[2]` | `com.apple.iokit.IONVMeFamily` |
| `AppleSPUVD6287` | `[2]` | `com.apple.driver.AppleALSColorSensor` (class string `AppleSPUVD6287` / `site.AppleSPUVD6287` / `AppleSPUVD6287.cpp` land here; kext defines the sensor class, not a user client) |
| `H1xANELoadBalancer` | `[1]` | `com.apple.driver.AppleH16ANEInterface` |

`H1xANELoadBalancer` is `types=[1]` (a bare `IOService`); its external-method
surface is the ANE user client (`H11ANEIn` / `H1xANELoadBalancer` client) in the
same kext.

## 1. External-method tables and structure sizes `[O]`

`AppleEmbeddedTempSensor` — classic `IOExternalMethod` table stride `0x18`
(`stIn`/`stOut` at `+0x0c`/`+0x14`):

| table VA | n | selector sizes |
| --- | --- | --- |
| `0xfffffff007e53de0` | 6 | all `structIn=0`, `structOut=0` (scalars: `sIn∈{2,1,2,1,1,0}`, `sOut∈{0,1,0,1,0,1}`) |

No selector carries a structured input. The dispatcher allocates nothing from
caller size on this table.

`IONVMeFamily` — three classic tables:

| table VA | n | selector sizes |
| --- | --- | --- |
| `0xfffffff00813df90` | 3 | all `stIn=0` |
| `0xfffffff008142a28` | 9 | `stIn=0`; selectors 0–2 have `structOut=0x118` (fixed 280-byte output), otherwise scalar |
| `0xfffffff008142b18` | 7 | all `stIn=0`, scalar out |

Every entry has `structIn=0`. The `0x118` outputs are dispatcher-allocated
kernel buffers of fixed size, not caller-sized. No `kIOUCVariableStructureSize`.

`AppleHapticsSupportLEAP` — dispatch2022 table (`uc23_table.py`):

| table VA | n | selector sizes | entitlement |
| --- | --- | --- | --- |
| `0xfffffff007edc7a0` | 2 | `stIn=0`, `stOut=0` | `com.apple.ahs.poweruserclientaccess` |

Scalar-only and entitlement-gated: not ordinary-app-openable in practice.

`AppleH16ANEInterface` — dispatch2022 tables, all fixed `structIn`:

| table VA | n | client class | selector sizes |
| --- | --- | --- | --- |
| `0xfffffff007e88c58` | 26 | `H11ANEIn` | fixed `stIn ∈ {0x68,0x948,0x20,0x38,0x10,0x18,0x28,0xc20,0x820}` |
| `0xfffffff007e88f00` | 9 | `H1xANELoadBalancer` | same fixed sizes |

No `0xffffffff` (variable) `structIn`/`structOut` in either table, so the
dispatcher bounds every structured input before the handler runs.

`AppleSPU` — dispatch2022 tables backing the `AppleSPUHIDDriverUserClient`
(the client class the `AppleSPUVD6287` node shares; re-derived in
`wave1_hid_spu`):

| table VA | n | variable-size selectors |
| --- | --- | --- |
| `0xfffffff007fc1a98` | 4 | sel0 `stIn=0xffffffff` (VAR-IN); sel1 `stOut=0xffffffff`; sel2 VAR-IN+VAR-OUT; sel3 fixed |
| `0xfffffff007fc4ae8` | 3 | sel0 `stOut=0xffffffff`; sel2 `stOut=0xffffffff` |

These are the only variable-size selectors in the six-service set; §2 traces
them.

## 2. Input-derived index / length / pointer trace `[O]`

- **Temperature sensors (`AppleEmbeddedTempSensor`).** All external methods
  have `structIn=0`; the dispatcher copies no input. `sIn`/`sOut` scalars feed
  array-less integer arguments only. No index/length/pointer from the caller
  reaches a store. Additional gate strings present `[O]`:
  `com.apple.private.aets.user-access` (`AppleDieTempControllerUserClient`),
  and an `ApplePMGRTempUserClient`; the plain-uid path is the scalar read.
- **`AHSTemperatureReporter`.** 2 scalar selectors, entitlement-gated; no
  structured input.
- **`AppleEmbeddedNVMeTemperatureSensor`.** `structIn=0` on all 19 entries; the
  `0x118` output is kernel-allocated. No caller index/length.
- **`H1xANELoadBalancer` / `H11ANEIn`.** All `structIn` fixed; the dispatcher
  validates the fixed size, so no caller-derived length. The 23F77-added
  helper `0x89eff54` (below) is the only new store site in the kext and it is a
  fixed-size boolean getter.
- **`AppleSPUVD6287` (AppleSPU VAR selectors).** The two VAR-IN handlers
  (`0x92b674c`, `0x92b696c`) and the VAR-OUT handlers (`0x92b9bd0`,
  `0x92b9cc8`) were disassembled. The positional index taken from the input
  struct is bounded before use:
  ```
  0x92b69ec  cmp  x9, #2
  0x92b69f0  b.lo 0x92b6b5c          ; reject
  0x92b69f4  cmp  x8, #0xff          ; x8 = in[0x20]->[0]
  0x92b69f8  b.hi 0x92b6b5c          ; reject
  0x92b69fc  ldr  x0, [x19, #0x40]   ; kernel object, not caller pointer
  ```
  The VAR-OUT handlers write a fixed `0x20`-byte result
  (`0x92b9c3c stp q0, q1, [x8]`, `str w8,[x19,#0x60]`) into the
  dispatcher-allocated output, and read the input length from
  `[x19,#0x60]` only to compare against `#0x20`
  (`0x92b9c10 cmp w8, #0x20 ; b.ne bail`). No caller-selected destination,
  no caller-supplied copy length. This reproduces the `wave1_hid_spu` clean
  negative on the same two tables.

Result: **no external-method selector in the six services funnels a
caller-controlled index, length, or pointer into an unbounded store or a
caller-selected write destination.**

## 3. `23E254` → `23F77` delta `[O]`

`kext_semdiff --summary`, all six kexts show `__text` deltas of `0x0` or two
small stubs — i.e. near-identical code, recompile churn only:

| kext | funcs | `__text` | changed | added / removed |
| --- | --- | --- | --- | --- |
| `AppleHapticsSupportLEAP` | 1160→1160 | `+0x0` | 9 paired | 0 / 0 |
| `AppleEmbeddedTempSensor` | 561→561 | `+0x0` | 1 paired | 0 / 0 |
| `AppleSPU` | 2238→2238 | `+0x0` | 8 paired | 0 / 0 |
| `AppleALSColorSensor` | 368→368 | `+0x0` | 3 paired | 0 / 0 |
| `AppleH16ANEInterface` | 3577→3577 | `-0xe0` | 23 paired | 2 added / 2 removed |
| `com.apple.iokit.IONVMeFamily` | 3378→3378 | `+0x0` | 11 paired | 1 added / 1 removed |

The changed pairs are immediate/string-offset churn (e.g. the
`AppleEmbeddedTempSensor` pair `0xfffffff00890b680 → 0xfffffff00890fa80` is a
single `add x0, x0, #9` → `add x0, x0, #N` string-offset fold; AHS pairs add
`#6`/`#8` string offsets). No new `cmp`+branch guard is inserted in front of a
store of caller-influenced data in any of the six.

Only substantive add: `AppleH16ANEInterface` `0xfffffff0089eff54` (len `0x158`,
paired with removal of the old `0xfffffff0089ebf0c`). It is an out-of-line
getter called from ONE site, `0xfffffff008a1f0d4`:

```
0x89eff90  add  x9, sp, #0x18          ; local struct
0x89efff0  bl   0xfffffff008a92f6c     ; fetch state
0x89efff4  cbz  w0, 0xfffffff0089f003c ; success path
...
0x89f0044  ldrb w8, [x8, #0x18]
0x89f0048  and  w8, w8, #1
0x89f004c  strb w8, [x20]              ; 1 byte, value ∈ {0,1}
```

`x20` is the caller output byte and the stored value is a masked kernel
boolean; the sibling `cmp w8, #3 ; b.hi` at `0x89f0008` bounds a kernel-owned
table index, not a caller value. No length, no index, no caller destination.

## 4. `23E254` → `24A446` delta `[O]`

`kext_semdiff --summary`:

| kext | changed | added / removed |
| --- | --- | --- |
| `AppleHapticsSupportLEAP` | 707 paired | 42 / 1 |
| `AppleEmbeddedTempSensor` | 293 paired | 1 / 1 |
| `AppleSPU` | 1221 paired | 195 / 103 |
| `AppleALSColorSensor` | 192 paired | 298 / 24 |
| `AppleH16ANEInterface` | 1001 paired | 3483 / 2101 |
| `com.apple.iokit.IONVMeFamily` | 1455 paired | 280 / 69 |

These are major-bump refactors (large added/removed sets), not targeted guards.
For the two kexts where a register-indexed-store delta is directly comparable,
`wave1_hid_spu` already reports the `23E254→24A446` delta as a **clean negative**
(IOHIDFamily and `AppleSPU*`: `0 guard→indexed-store` hunk; the HID caps-table
fixed-index OOB read persists into 27.0.1). No added bound around a
caller-derived index/length was found for any of the six on this axis.

## 5. Triage of the untriaged rows

### 5a. AppleProxDriver `0xfffffff0090e3cf0` / `0xfffffff0090e4424` `[O]`

New in 23F77 (removed from the 23E254 big dispatcher `0xfffffff0090de108`).
They are **custom selector bodies**, not destructors: `0x90e3cf0` switches on
`w4 ∈ {0xa0…0xa8}` and `0x90e4424` on an enum taken from `[x1]` (`0`,`1`,`2`,
then `sub w8, w1, #4 ; cmp w8, #2 ; b.lo` for `4`,`5`, `3`/`6` elsewhere — the
`sub #4/#2` bound found by the guard sweep). Each arm:

- zero-fills a fixed stack struct (`stp q0,q0,[sp]`),
- fetches a property/object through a PAC vtable call
  (`ldr x8,[x16,#0xb0]! ; blraa`, and `+0x148`),
- compares the returned size against a fixed constant (`#0x6c`, `#0x8c`,
  `#0xa`, `#0x38`, `#0x75`) before use.

All stores are to **stack slots** or to **vtable-fetched kernel objects**; no
store base derives from `w4`, `x0`, `x1`, or the input buffer `x20`. Neither
function has a plain `bl` caller (vtable-dispatched) `[O]`. Classification:
new fixed-format proximity-message handlers; **no caller-controlled write
destination or length.** (This supersedes the earlier "PAC destructor" note.)

### 5b. ApplePMGR validate-store rows `[O]`

New in 23F77: `0xfffffff008f97688` (34 ins), `0x8f97710` (35), `0x8f97814`
(33), `0x8f97930` (30). Shape:

```
0x8f97688 ... cmp w1, #N ; b.ls ... ; sub w8, w1, #N ; cmp w8, #6 ; b.hs ...
```

These are array/index **bound helpers** (bound 6, or 5 in `0x8f97814` and a
`madd`-guarded variant in `0x8f97930`), called with a kernel-internal count,
and the sibling changed function `0x8f90cfc → 0x8f953ec` only adds such a
helper call plus a state-byte store `strb w20,[x19,#N]`. ApplePMGR is **not**
in the app-openable list; its user client is entitlement-gated
(`com.apple.private.ApplePMGRUserClient.get-bpr`). Classification: upstream
hardening in a non-app-openable kext; the stored value is a state byte into a
kernel object, not caller data.

## 6. The 32 new-in-23F77 store+cmp+branch rows `[O]`

`/tmp/guardfilter.py` over `/tmp/bdguard_23F77.json` (297 kexts) yields **87**
store+cmp+branch rows; **55** have an old-side VA (the rows already classified
in `whole_kext_guard_and_const_delta_2026-12-03.md`) and **32** are new
functions (`va_old=None`) — the campaign's "32 new-in-23F77 validate-store
rows". Distribution:

| kext | new rows |
| --- | --- |
| `com.apple.driver.ApplePearlSEPDriver` | 9 |
| `com.apple.kec.corecrypto` | 7 |
| `com.apple.filesystems.apfs` | 5 |
| `com.apple.driver.ApplePMGR` | 4 |
| `com.apple.driver.AppleProxDriver` | 2 |
| `com.apple.driver.AppleH16ANEInterface` | 1 |
| `com.apple.driver.AppleMobileFileIntegrity` | 1 |
| `com.apple.driver.AppleSEPManager` | 1 |
| `com.apple.driver.IODARTFamily` | 1 |
| `com.apple.kernel` | 1 |

Classification:

- **App-openable kexts (3 rows).** `AppleH16ANEInterface` `0x89eff54` = the
  fixed-size boolean getter of §3 (no caller dest/len). `AppleProxDriver`
  `0x90e3cf0` / `0x90e4424` = the custom selector bodies of §5a (fixed-format
  parse; not a 2022-table handler). None is a caller-length→copy OOB write.
- **Non-app-openable kexts (29 rows).** `PearlSEPDriver` (Face-ID SEP state
  bytes), `corecrypto` (symmetric/hash context settlement), `apfs` (container/
  media state), `ApplePMGR` (the §5b bound helpers),
  `AppleMobileFileIntegrity`, `AppleSEPManager`, `IODARTFamily`, and one
  `com.apple.kernel` row (`0xfffffff00a664f98` = the FLEH full-save handler,
  the hardening gate of `whole_kext_guard_and_const_delta_2026-12-03.md §3`).
  All store fixed-size state into kernel objects or are the entry `stp`
  prologues the filter matches; none matches the
  caller-length→copy-OOB-write shape, and none is uid-501-reachable through
  the six services.

## 7. Verdict `[O]`

1. All six app-openable sensor/misc services expose external-method tables
   whose structured inputs are **fixed size** (`structIn=0` everywhere) except
   the two shared `AppleSPU` tables, whose VAR selectors are bounded (`cmp
   index,#0xff` / `cmp len,#0x20`).
2. No selector in the six services funnels a caller-controlled index, length,
   or pointer into an unbounded store or a caller-selected write destination.
3. `23E254→23F77` is recompile churn for all six kexts; the only added store
   site in an app-openable kext is a fixed-size boolean getter. The two
   AppleProxDriver added bodies are fixed-format message handlers. The ApplePMGR
   added helpers are bounds for a non-app-openable, entitlement-gated client.
4. The 32 new-in-23F77 store+cmp+branch rows are upstream hardening across
   non-app-openable kexts (plus three fixed-format handlers in app-openable
   kexts); none is a caller-length→copy OOB write.
5. No `kwrite` backend is produced. RUNG 1 (scoping record).

## 8. Reproduce

```text
# tables / structure sizes
python3 lab/kc/uc23_table.py 0xfffffff007edc7a0      # AHS (2022)
python3 lab/kc/uc23_table.py 0xfffffff007fc1a98      # AppleSPU (2022, VAR)
python3 lab/kc/method_table.py                       # classic + 2022 scan
# deltas
python3 lab/kc/kext_semdiff.py <23E254> <23F77>  com.apple.driver.AppleH16ANEInterface --summary
python3 lab/kc/kext_semdiff.py <23E254> <24A446> com.apple.driver.AppleALSColorSensor --summary
# store-guard rows
python3 /tmp/guardfilter.py /tmp/bdguard_23F77.json
```

Artifacts: `/tmp/sd_*_23F77.txt` (per-kext semdiffs),
`/tmp/bdguard_23F77.json` (whole-kext sweep).

## 9. Limits

- Static only; no device command was run.
- The 2022-table decode requires the `structIn=0xffffffff` tolerance; a decoder
  that rejects `structIn>0x20000` mis-reads the AppleSPU VAR tables.
- `AppleProxDriver` and `ApplePMGR` are not app-openable; their rows are
  upstream hardening leads only.

