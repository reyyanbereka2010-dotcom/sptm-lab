# Priority-CVE triage against 24A446 (iOS 27.0.1) — 2026-11-03

**Scope.** The operator's prioritised list of bugs fixed in iOS 27.2 (hence live
on 24A446 on iPhone14,6 / A15): 112477, 112576, 112606, 65350, 112679, 65385
(High) and 112515, 112625, 86969 (Medium). This report asks one question per
CVE: *does it give an app-reachable kernel-memory primitive on 24A446 that is
localisable in the 24A446→24B119 delta?* Section 8 extends the same question to
the app-reachable "write/corrupt kernel memory" rows the 27.2 advisory names but
the operator's list omitted (ANE, IOMobileFrameBuffer, and the extra Kernel/Ave
rows).

**Method.** Function-granular semantic diff of every kext (`lab/kc/semdiff.py`,
`lab/kc/patch_hunt_sem.py`) plus the main-kernel skeleton diff already on record
(`/tmp/sk_kernel.txt`, STATUS 101). **A blind spot in the diff tool was found and
fixed this session** (below), which changed the kernel-wide ranking. All
on-device facts are from the previous session's MiPhone campaigns.

## 0. Tool correction (changes the ranking)

`semdiff.shape` blanked `adrp` immediates but **not `adr`**. An `adr xN,#imm`
is a PC-relative pointer to a nearby table (usually a switch/jump table); the
table moves between builds, so the immediate is address-derived and must be
blanked exactly like an `adrp` page. Keeping it flagged **every** jump-table
dispatcher as "changed". Measured effect of the fix:

| kext | before | after |
|---|---|---|
| `com.apple.driver.AppleJPEGDriver` | 10 "changed" | **0** |
| kexts with ≥1 semantic change (kernel-wide) | 138 | **115** |
| `com.apple.iokit.IOSurface` | 9 | 9 (real, unchanged) |

Residual, still-unfixed noise: `add xN,xM,#imm` struct-field offsets register as
changes (IOReportFamily 0xa0→0x98 ×9; AppleProResHW ×36 are *all* `add`-immediate;
IOHIDFamily offset 0xcb8→0xe48 and 31 `ldr`→`ldp` pair-merges). So the remaining
counts are **upper bounds** on real logic change.

The kernel proper carries `LC_SYMTAB` with **`nsyms = 0`** — stripped, no
function names — so a changed core-kernel function cannot be named from the
image. This is why the four core-kernel CVEs below cannot be pinned to a
function by name.

**Update (STATUS 142).** The main-kernel half of this report originally rested
on `/tmp/sk_kernel.txt` (kskeldiff), a mnemonic-skeleton diff with a global
`SequenceMatcher`. That alignment **mis-pairs** relocated-but-identical
functions (proved: `in_multi_detach` is byte-identical across builds yet was
listed as a change), so its "356 changed fns" is void. It is replaced by
`lab/kc/kernel_func_match.py` (per-function mnemonic-multiset key:
14,652 shared keys, 606 A-only, 1,005 B-only), `lab/kc/delta_string_fingerprint.py`
(names them by their literals: 218 with ≥1 literal, 105 with a literal absent
from A446), and `lab/kc/kernel_bound_const.py` (comparison-immediate delta, 4
hits — all benign), which also closes the constant-only blind spot. The
conclusions below are re-derived on that basis; the counts change, the verdict
does not.

## 1. Per-CVE result

| CVE | Pr. | Advisory component | Candidate object | Delta evidence | App-reachable? | Primitive | uid-0 |
|---|---|---|---|---|---|---|---|
| 112477 | High | IOSurface, race | `com.apple.iokit.IOSurface` (9 chg) | gate +helper3 not-ready flag, re-derived; 2.6M-insert on-device campaign | yes (`IOSurfaceRoot`) | **silent UAF** — freed client deref, no panic, no observable win | ✗ |
| 112576 | High | Kernel, COW/memory integrity | `com.apple.kernel` | **re-derived** (STATUS 142): reliable mnemonic-multiset matcher, 1,005 B-only fns / 105 with a novel literal; comparison-immediate delta across all shared-key fns finds **no** silent bound-constant change (only 2 grown tables) → the delta is *additive*; no named check on an app-reachable store | syscall | integrity / read `[I]`, not localised | ✗ |
| 112606 | High | Kernel, type confusion | `com.apple.kernel` | as 112576; no silent constant change and no additive type-tag check on an app-reachable store (skywalk `pkt_pflags` wrap checks are pre-existing — only their log strings are new) | syscall | `[I]`, not localised | ✗ |
| 65350 | High | Kernel, UAF | `com.apple.kernel` | **re-derived** (STATUS 142): the only core-kernel deferral/UAF machinery is the multicast IGMP/MLD deferred teardown (`inm_in_dtle`/`inm_dtlecnt`, new in B119); its free path is `*_domifdetach` → interface-detach, **not** uid-501-triggerable | syscall | `[I]` | ✗ |
| 112679 | High | Kernel, UAF | `com.apple.kernel` | as 65350 | syscall | `[I]` | ✗ |
| 65385 | High | IOKit, OOB **write** | unresolved | the delta has **no** indexed-store insert in any IOKit family; the "app-reachable IOKit surface = 4 services" claim is **retracted** (see §5 — a census finds ~20 classes), so the old "all audited to closure" no longer holds | ? | OOB write `[I]`, **not localised** | ✗ |
| 112515 | Med | IOHIDFamily, OOB **read** | `com.apple.iokit.IOHIDFamily` (47 chg) | the 47 are ldp pair-merges + register churn; **no** localisable bounds fix (max net bound-op gain +1). **But** an app-reachable IOHID user client *was* found (below) | **yes — measured** | OOB read → leak, not localised | ✗ |
| 112625 | Med | ImageIO, int underflow | **userspace** (not in kernelcache) | — | in-process | n/a kernel | ✗ |
| 86969 | Med | CoreAudio/CoreMedia, OOB write | **userspace** (not in kernelcache) | — | — | n/a kernel | ✗ |

`[I]` marks the four core-kernel rows and 65385: the mapping from the advisory's
component to a binary function is **inferred**, not observed, because the image
is stripped. `[O]` marks everything measured directly.

## 2. Why this is consistent with the prior ledger, not a contradiction

STATUS 100/101/102 already skeleton-diffed all 81 changed kexts **and** the main
kernel syscall surface and found **no app-reachable OOB write and no uid-0
path**: the 27.2 delta is a *validation* pass (reject malformed
lengths/counts/indices before use) ⇒ OOB **reads / DoS**, not a controlled
write. This triage reproduces that from a different tool and adds the `adr`
correction; it does not overturn it. Two adjacent facts:

- `com.apple.driver.AppleAVE2` was called a bare **version bump**; the
  **name-level delta is in fact additive** — 3 new `AVE_*` functions plus a
  ~12-field encoder **session-config (`pInfo`) validator** added to
  `AVE_Client_CheckInfo` (STATUS 141). The prior `NumberOfTemporalLayers`
  campaign stays **retracted** (STATUS item 2: the value never carried), but the
  `pInfo` validation surface is re-opened as an app-reachability candidate.
  Still no proven app-controlled kernel write.
- `com.apple.iokit.IOReportFamily`'s 9 changes are a **struct size** change
  (`mov w2,#0xa0`→`#0x98`), not a security fix.

## 3. Consequence for uid 0

No member of the list yields an **app-reachable kernel-write** primitive that is
localisable in the 24A446→24B119 delta. Combined with the already-closed routes
(STATUS items 69–72: Metal `bytesNoCopy` DART stale-map closed; out-of-process
AVC decode fuzz rounds 1–3 negative; IOSurface race silent; shading/PDF
in-process), the delta-mining approach to this list is **exhausted**.

The only list member that is a memory-safety bug in an *app-adjacent* IOKit
family is **112515 (IOHIDFamily OOB read)**. Its value is not uid 0 directly but
a **kernel-memory read → KASLR/info leak**, i.e. stage-1 of a chain.

**Step 1 (reachability gate) is DONE, and it is positive but the surface is
CLOSED [O].** On-device from the uid-501 app, no entitlement,
`IOServiceOpen(…, type 2)` succeeds on both `IOHIDEventService` and
`IOHIDEventDriver` (types 0/1/3 → `0xe00002c2`), so an **app-reachable IOHIDFamily
user client exists**. The client is `IOHIDEventServiceFastPathUserClient`
(dispatch table `0xfffffff008015d00`, selectors 0/1/2). Full static decode plus
on-device exercise gives, repeatably: `sel0 → 0xe00002c5` (the fast-path *open*,
which never sets the `+0x108` gate because the backing service's delegate
`+0x680` refuses), `sel1 → 0x0`, `sel2 → 0xe00002cd` (the gated `_copyEvent`).
The two structured-input descriptor builders reached *before* the gate are
bounded (`len>=4`, in-bounds first/last-byte reads) and malformed payloads
(`structInSize` 0…65536, first byte `0xd4`, both `s1` branches) return clean
errors with no panic. **Conclusion: the IOHID type-2 client is inert for a
uid-501 app — no OOB read, no leak, no write.** Every HID event service class
shares this one inert surface (see §5).

This also corrects the "exactly four services" ledger line (item 4) — but in the
opposite direction from a single extra class: see §5.

**Caveat (why 112515 is still not localised).** IOHIDFamily's 27.2 delta is 47
index-aligned changed functions, and a multiset delta on the address-blind canon
shows every change is codegen churn (register renames, `ldr`→`ldp` merges, struct
offset `0xcb8`→`0xe48`); max net bound-op gain is **+1**. So Apple's 112515 fix
is **not present as a localisable bounds change** in this delta — the
reachability finding identifies *where* to look, it does not yet identify *what*
the bug is.

## 4. Tools / reproducibility

- `lab/kc/semdiff.py` — address-blind semantic function diff (fixed this
  session: `adr` now blanked). `semdiff.py <old> <new> <kext> --show N`.
- `lab/kc/kext_func_diff.py` — section/split/normalise primitives (restored).
- `lab/kc/patch_hunt_sem.py` — kernel-wide ranking; output
  `results/patch_hunt_sem.json` (pre-fix) / `/tmp/patch_hunt_sem2.json` (fixed).
- `/tmp/sk_kernel.txt`, `/tmp/kfilter.py` — main-kernel skeleton diff + write-shape
  filter (STATUS 101). **Superseded** — its global alignment mis-pairs relocated
  functions (STATUS 142.1).
- `lab/kc/kernel_func_match.py` — reliable per-function mnemonic-multiset
  changed-function matcher for the stripped kernel (`--json`, `--strings`).
- `lab/kc/delta_string_fingerprint.py` — `KernelStrings`: names a stripped
  function by the literals it materialises; `--kfm`/`--diff`.
- `lab/kc/kernel_func_align.py` — difflib-aligned per-function added-mnemonic
  delta + `bound_gain` (`--min-bound`, `--all`).
- `lab/kc/kernel_bound_const.py` — comparison-immediate (`cmp/cmn/tst/…`) delta
  over shared-mnemonic-key functions: closes the constant-only blind spot.
- `lab/kc/strrefs.py` — literal→function xref, incl. `--new-vs <other build>`.

## 5. App-reachable IOKit census — retracts "exactly four services" [O]

The "app-reachable IOKit surface is exactly four services" line (STATUS item 4)
was produced by a **candidate list**, not a census — and the IOHID find proved a
class the list never named was reachable. New tool `ioscensus` (in
`JBApp/SSHServer.swift`) closes that gap: `IOServiceMatching("IOService")` matches
every instance, and each instance is offered `IOServiceOpen(type 0..3)`.

```
ioscensus 30     # uid 501, no entitlement
  scanned 1081 IOService instances
  openable (class,type) pairs: 32, across 20 classes
```

Openable classes: `AppleCLCD2`, `AppleJPEGDriver`, `AppleKeyStore`,
`AppleM2ScalerCSCDriver` (all types 0–3); `AGXAcceleratorG14P`,
`H1xANELoadBalancer` (type 1); `IOSurfaceRoot` (type 0); and
`AHSTemperatureReporter`, `AppleARMPMUPowerSensor`, `AppleARMPMUTempSensor`,
`AppleEmbeddedNVMeTemperatureSensor`, `AppleICA60`, `AppleM68Buttons`,
`AppleProxHIDEventDriver`, `AppleSPUButtonDriver`, `AppleSPUCT709`,
`AppleSPUHIDDriver`, `AppleSPUMesaDriver`, `IOHIDEventDriver` (type 2 — all the
inert IOHID fast-path client). `IOMobileFramebuffer` no longer opens as its own
class; the display chain goes through `AppleCLCD2`.

`ioscensus sweep` (7680 `IOConnectCallMethod` calls) finds the responsive
selectors: `AppleM2ScalerCSCDriver` **314** non-BadArgument, `AppleKeyStore`
**169** (`sel0`/`sel1` return `0x0` at every shape), `AppleCLCD2` **29**,
`IOSurfaceRoot` **6**, `AGXAcceleratorG14P` **4**, `H1xANELoadBalancer` **2**,
and 3 each for the twelve HID services. The two largest structured-input
surfaces — `AppleM2ScalerCSCDriver` (= `IOSurfaceAccelerator`, a scaler with
size arithmetic) and `AppleCLCD2` (display) — are the concrete next audit
targets; `method_table.py` finds **0** 2022-style tables in
`AppleM2ScalerCSCDriver`, so the client's dispatch mechanism (legacy
`IOExternalMethodDispatch`, or a client class defined outside the kext) still
has to be localised before any method can be audited. This does **not** change
§3's conclusion for
112515, but it invalidates the premise that the surface was already fully
enumerated.

## 6. Follow-up: the two "next targets" from §5 are closed, and IOSurface is now exhaustive [O]

§5 named `AppleM2ScalerCSCDriver` and `AppleCLCD2` as the concrete next audit
targets. Both are now closed, plus the two largest remaining surfaces:

| surface | result | ledger |
|---|---|---|
| `AppleM2ScalerCSCDriver` (`IOSurfaceAcceleratorClient`) | legacy 0x30-byte `IOExternalMethod` table at `0x7e42e70`; 12 selectors, all handlers read; sels 0/2/3 dead, rest bounded | STATUS 125 |
| `AppleCLCD2` | opens `IOMobileFramebufferUserClient`; equivalence closure | STATUS 126 |
| `AppleKeyStore` | scalar-only, gated (`sel0/1` only) | STATUS 127 |
| `IOSurfaceRootUserClient` | 60 selectors × 2 tables, **every** handler audited transitively to depth 4 | STATUS 131 + 135 |

The IOSurface row is the one that changes a §3 premise. Item 131 audited only
the 15 variable-size handlers and flagged the rest as remaining work. A new
interprocedural tool (`lab/kc/uc_flow_audit.py`: CFG worklist + per-register
buffer tags, positional propagation across intra-kext calls to depth 4) now
covers **60×2 entries, 116 functions, 8520 distinct instructions, 558 distinct
store sites** and finds **no store that ends beyond the entry's declared
structure size and no length-derived (user-offset) store**. The single write
into a variable-size output (sel10) is gated on
`structureInputSize >= 13 && structureOutputSize >= 13`.

Consequence for the CVE list: `65385` ("IOKit OOB **write**") has no instance in
any app-reachable user client on 24A446, the IOSurface family included. With
`112477` (race, not groomable — STATUS 133) and the IOGPU command path
(STATUS 134) also closed, §3's conclusion is unchanged and now rests on a
complete enumeration rather than on sampling.

## 7. Last open dimension closed: the scaler user-pointer path [O]/[I]

The scaler row of §6 was the only one still closed *qualitatively*. Its
`sel4` handler (`0x8d03038` → `0x8d02c44` → `0x8d021a8`) takes an 8-byte field
from the app's 32-byte `structureInput` (`inStruct+0x18`) and passes it as the
**address** argument of a memory-descriptor factory (`0x8dee258`). If that
address were used raw, it would be a kernel-pointer dereference.

It is not. The same factory stub, with the same four-argument shape, is used by
`sel7` (`0x8d0309c`), a confirmed app-facing selector whose purpose is to map a
caller buffer: it calls `withAddressRange(inStruct[0], [self+0x148], 3,
[self+0x130])`. So `0x8dee258` is
`IOMemoryDescriptor::withAddressRange(address, length, options, task)` and the
address is resolved in `task`'s map. `[self+0x130]` is set by the client
factory `0x8d023b4`, called from `newUserClient` (`0x8d440a0`) with
`x1 = owningTask` — the app's own task. A kernel address supplied by the app is
therefore not mappable and the call returns NULL (`0xe00002bd`); the length is
HW-derived and `options=2` is `kIODirectionOut`.

So the scaler path yields no kernel-pointer dereference and no kernel write.
`65385` remains with **no instance** in any app-reachable client, and the
app-reachable IOKit surface on 24A446 is now closed at the mechanism level, not
by sampling.

## 8. The 27.2 advisory names app-reachable "write kernel memory" bugs the operator's list never had [O]

§1–§7 answered the operator's nine CVEs. Re-parsing the whole 27.2 advisory
(`reports/apple_ios_27.2_security_content.snapshot.txt`, **160 CVEs**, keyed by
the owning `### component` header rather than the credit line) turns up **more
app-reachable "write / corrupt kernel memory" rows that no prior item triaged**.
Two are *directly* openable from uid 501 with no entitlement.

| CVE | component | impact | app-reachable from uid 501? | status here |
|---|---|---|---|---|
| 112696 | Apple Neural Engine | corrupt kernel memory | **direct** — `H1xANELoadBalancer` type 1 (census) | **CLOSED**, §8.1 |
| 84494 | Apple Neural Engine | **write** kernel memory | **direct** — same client | **CLOSED**, §8.1 |
| 112459 | IOMobileFrameBuffer | corrupt kernel memory (race) | **direct** — `AppleCLCD2` → `IOMobileFramebufferUserClient` | fix not in client code, §8.2 |
| 112468 / 112469 / 112470 / 112689 | AVEVideoEncoder | corrupt kernel memory | indirect — encode runs in the VT daemon | **re-opened**: 27.2 adds encoder **session-config (`pInfo`) validation** in `AVE_Client_CheckInfo` (STATUS 141); the missing caps leave counts feeding downstream array writes unclamped. No proven app-controlled write yet — needs device |
| 112474 / 112507 / 84495 | Kernel | **write** kernel memory | indirect — core syscall surface | **112507 re-aimed** (STATUS 142): the NECP socket-resolver-signature **TLV parser** `necp_set_socket_resolver_signature_from_parameters` (`0xa51f4f4`→`0xa5608e0`, 248→448 insns) is rewritten in 27.2 with new TLV-length caps + bounds and the new `%s: Invalid TLV length (%u)` string; reached from the `setsockopt` control path (`mptcp_subflow_sosetopt` ← `0xa807a4c`). Reach and OOB store both `[I]` |
| 112514 / 112517 | Kernel | corrupt kernel memory | indirect — core kernel | multicast IGMP/MLD **deferred-teardown UAF** is the matching cluster (STATUS 142.3), but the release path is interface-detach, not app-reachable |

This does **not** change the uid-0 verdict: neither new direct row yields a
kernel-write primitive. It does widen the CVE set the triage has now actually
audited from nine to the full advisory.

### 8.1 ANE (112696 / 84494) — a bigger surface than the earlier sweep saw, and clean [O]

STATUS 129 reported "2 trivial selectors" from an on-device sweep. That was a
property of the **sweep shapes**, not the surface: the ANE client uses the
shared 2022 generic dispatcher (`0xa9d0774`, the same one IOSurface/IMF use,
via the `+0x5d0` override `0x8a026ac`), whose rule is *exact-size* — the input/
output structure sizes and scalar counts must match the entry's declaration.
Decoding the table `com.apple.driver.AppleH11ANEInterface 0xfffffff007dcf878`
(stride `0x28`, `{fn, siC, stS, soC, stO}`) gives **11 active selectors**.

The interprocedural buffer-tag audit (`lab/kc/uc_flow_audit.py
com.apple.driver.AppleH11ANEInterface 0xfffffff007dcf878 --count 16 --stride
0x28 --depth 5`) covers **57 functions, 11005 instructions, 988 store sites**
and finds **0 violations**: no store ends beyond its declared structure size and
no length-derived (user-offset) store. With `SOUT` shrunk to 0 as the
sensitivity control, the true output high-water marks are sel 0 `0x88`/decl
`0x88`, sel 4 `0x38`/`0x38`, sel 10 `0x18`/`0x18` (all **exact**), sel 7
`0x7c`/`0x80` (in-bounds) — a non-vacuous bound. This closes the app-reachable
write claim of 112696/84494 under the same lens that closed IOSurface (§6).

### 8.2 IMF (112459) is a race whose fix is not in the app-reachable code [O]/[I]

The IMF client (`IOMobileFramebufferUserClient`, STATUS 107/120/126) is
byte-identical between 24A446 and 24B119: `semdiff` finds **0** of
`IOMobileGraphicsFamily`'s 134 semantically-changed functions in the client
region `0x9ac8xxx`–`0x9acbxxx`, and a forward `bl` closure (depth 6) from the
table's 92 handlers intersects the 134 changed functions in **∅**. So
112459's "improved state handling" is either an *indirectly* called provider
method (invisible to the `bl` closure because provider calls go through a
vtable — STATUS 107's stated limit) or core-kernel. [O] for the client-code
identity; [I] for the fix location. Like the IOSurface race (STATUS 133) it
would need a groomable victim, and the client objects are `kalloc_type`-
segregated.

### 8.3 Consequence

The operator's list plus the four extra rows above are now the complete
app-reachable "write/corrupt kernel memory" set from the 27.2 advisory, and none
yields a kernel-write primitive on 24A446. The residual rows are core-kernel or
reachable only through the out-of-process VT daemon. No root / kernel R/W
claimed; STATUS 137 carries the full record.

**Update (STATUS 142).** The core-kernel rows are no longer "unlocalisable": a
reliable mnemonic-multiset matcher plus a comparison-immediate delta show the
27.2 core-kernel delta is an *additive* BSD-net/skywalk/NECP/VM validation pass
with no silent bound-constant change. The only concrete app-adjacent write-shaped
lead is the **NECP socket-resolver-signature TLV parser** (`112507`; §8 table),
reached from `setsockopt` — a candidate to inspect on the device, not yet a
proven primitive.
