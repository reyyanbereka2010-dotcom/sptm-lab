# Blind-spot audit — the `+0x08` / stride-0x18-and-0x30 dispatch-map family (2026-11-25)

**Ask.** Audit the ~86 census-blind handlers of the `getTargetAndMethodForIndex` /
`getTargetAndTrapForIndex` selector-map family for a user-reachable kernel OOB
write or OOB read. The family was named by `T-CENSUS-SELMAP` (14 maps / 10 kexts /
114 distinct handlers, of which 86 are outside the 183-table `0x18`/`0x28`
census); the decisive question is whether any *app-openable* handler lets a
user-supplied size or index reach a copy or an indexed access without a bound
recomputed at the use.

**Builds.** A = `lab/kc/kernel-24A446.decompressed` (iOS 27.0.1); B =
`lab/kc/kernel-24B119.decompressed` (27.2). All addresses are static (unslid)
fileset VAs. Tools: `dis_va.py`, `selmap_vcall_audit.py`, `kds_b119.py`,
`arm64_sweep.disasm_all`; XNU source `xnu-12377.121.6` (to fix the
`IOExternalMethod` calling convention).

**One-line result.** **The blind-spot family yields no OOB primitive.**
Of the 86 census-blind handlers, only **12** sit on a class an app can actually
open — all twelve are `IOSurfaceAcceleratorClient` (kext
`com.apple.driver.AppleM2ScalerCSCDriver`, service `AppleM2ScalerCSCDriver`,
openable from uid 501). The other 74 belong to kexts that are **not**
app-openable. All 12 app-reachable handlers were disassembled on **both** builds:
each pins its structure size to an exact constant (or is an
`kIOReturnUnsupported` stub), and the one user-length copy —
`user_get_capabilities` (sel 11), which in A performs a member-size
`memset(output+0x298, size-0x298)` — is bounded because the framework clamps the
inband output count to `0x1000` (verified in the MIG stub). 27.2 (B) changed
`user_get_capabilities` (variable output → fixed `0x298`, memset removed) but
**added no bound that A lacks** anywhere on this kext's handler set: the
`kds_b119` guard-diff reports **0** M2Scaler functions with a newly-added
unsigned bound. Verdict: `cannot-determine` is not needed — every app-reachable
site is a verified negative.

Images / artifacts: `results/selmap_blindspot_2026-11-25/` (`inventory.json`,
`kds_m2s_guard_diff.json`, `vcall_fresh.json`).

---

## 1. Inventory — 14 maps, 114 handlers, and the census gap — [O]

`results/selmap_census_24A446_2026-11-15/selmap_dispatchers.json` gives 14 maps
across 10 kexts. Enumerated (per-kext slots / distinct handlers / census-blind):

| kext | slots | distinct | census-blind | app-openable? |
|---|---:|---:|---:|---|
| com.apple.driver.AppleActuatorDriver | 10 | 9 | 9 | no |
| com.apple.driver.AppleM2ScalerCSCDriver | 12 | 12 | **12** | **YES** (`AppleM2ScalerCSCDriver`) |
| com.apple.driver.AppleMultitouchDriver | 12 | 12 | 12 | no |
| com.apple.driver.AppleSMC | 3 | 3 | 3 | no |
| com.apple.driver.DiskImages | 2 | 2 | 2 | no |
| com.apple.driver.FairPlayIOKit | 21 | 21 | 21 | no |
| com.apple.iokit.IOAudio2Family | 18 | 17 | 17 | no |
| com.apple.iokit.IOGPUFamily | 28 | 15 | 0 | no |
| com.apple.iokit.IOStreamFamily | 10 | 10 | 10 | no |
| com.apple.iokit.IOSurface | 26 | 13 | 0 | YES (`IOSurfaceRoot`) |

Totals: **114 distinct handlers; 28 in the census (all IOGPUFamily + IOSurface);
86 census-blind.** `no` in the last column is against the on-device svcscan of
the real phone (`results/svcscan_openable_24A446.txt`, 21 openable classes).

---

## 2. Intersect with the 21 app-openable classes — the only handlers that matter — [O]

The openable classes (svcscan) are: `AGXAcceleratorG14P, AHSTemperatureReporter,
AppleARMPMUPowerSensor, AppleARMPMUTempSensor, AppleCLCD2,
AppleEmbeddedNVMeTemperatureSensor, AppleICA60, AppleJPEGDriver, AppleKeyStore,
AppleM2ScalerCSCDriver, AppleM68Buttons, AppleMesaShim, AppleProxHIDEventDriver,
AppleSPUButtonDriver, AppleSPUCT709, AppleSPUHIDDriver, AppleSPUMesaDriver,
AppleUserHIDEventService, H1xANELoadBalancer, IOHIDEventDriver, IOSurfaceRoot.`

Intersecting the 10 map-owning kexts with those services:

* **`IOSurfaceRoot` → `IOSurfaceRootUserClient`** — its 13 handlers are **already
  in the census** (the 28/114 overlap), so they are not part of this blind spot.
* **`AppleM2ScalerCSCDriver` → `IOSurfaceAcceleratorClient`** — 12 handlers,
  **all census-blind**. This is the entire app-reachable slice of the 86.
* **`AppleSMC` → `AppleSMCClient`** — 3 handlers, census-blind, but **`AppleSMC`
  is not in the openable set** (it appears in the all-383 class list, not the
  21 openable), so these are not app-reachable.
* Every other map-owning kext (Actuator, Multitouch, FairPlayIOKit, IOAudio2,
  IOGPU, DiskImages, IOStream) serves no openable service → its handlers are
  **not app-reachable**.

**`handlers_on_openable_classes = 12`** — the twelve `IOSurfaceAcceleratorClient`
handlers below. The premise "86 handlers on the app-reachable IOKit path were
never examined" is corrected: **74 of the 86 are not on an app-reachable class**,
and the reachable 12 are exactly the accelerator's user methods (which the
`T-ACCEL-TABLE` / `T-ACCEL-VCALL` passes partly covered by a different route —
see §5).

### The selector map (A), decoded

`getTargetAndMethodForIndex` (`0xfffffff008d01ffc`) returns `map + index*0x30`
(index ≤ 0xb) from `0xfffffff007e42e70`, with the `-fbounds-safety` poison idiom
(`movk x16,#0x2bad,lsl#48; csel`). The 0x30-byte entry is an iOS-27
`IOExternalMethod`: `{+0x00 object, +0x08 func, +0x10 reserved, +0x18 flags
(kIOUCTypeMask), +0x20 count0, +0x28 count1}` (decoded from the raw words; the
`+0x18` type field selects the shim, `+0x20`/`+0x28` are the size checks).
`IOUserClient::externalMethod` swiches on `method->flags & kIOUCTypeMask` to a
`shim_io_connect_method_*`, which validates the client size against `count0/1`
and then calls `(object->*func)(p1…p6)` — so the handler receives the **actual
kernel inband buffer and the client size**. This is what fixes what "user size"
means per selector.

---

## 3. The twelve app-reachable handlers, disassembled on A and B — [O]

All twelve are `IOSurfaceAcceleratorClient` methods. A→B VAs (function alignment
by normalized instruction signature, `kds_b119.load_fns`/`align`):

| sel | handler (A) | handler (B) | method | input binding (frameworks) | verdict |
|---:|---|---|---|---|---|
| 0 | `0xfffffff008d0329c` | stub | `user_capture_surface` | StructIStructO, count0=var | **stub**: `mov w0,#0x2c7; movk #0xe000` → `kIOReturnUnsupported` |
| 1 | `0xfffffff008d02b18` | `0xfffffff008d396ac` | `user_transform_surface(TransformSurfaceData*,u64)` | StructIStructO, count0=0x1b0, count1=0 | **closed**: `cmp x2,#0x1b0; b.ne` |
| 2 | `0xfffffff008d032ac` | stub | `user_abort_copies` | ScalarIScalarO | **stub** `kIOReturnUnsupported` |
| 3 | `0xfffffff008d032bc` | stub | `user_abort_captures` | ScalarIScalarO | **stub** `kIOReturnUnsupported` |
| 4 | `0xfffffff008d03038` | `0xfffffff008d39bcc` | `user_set_filter(SetFilterArgs*,u64)` | StructIStructO, count0=0x20 | **closed**: `cbz x1/x2`, tail-calls `0x8d02c44` |
| 5 | `0xfffffff008d02fd8` | `0xfffffff008d39b6c` | `user_get_iosurfaceaccelerator_id(u32*)` | ScalarIScalarO | writes one `u32` to scalar-out |
| 6 | `0xfffffff008d03248` | `0xfffffff008d39ddc` | `user_kernel_tests(IOSAKernelTestsArguments*,u64)` | StructIStructO, count0=0xfa8 | **closed**: `cmp x2,#0xfa8` + `ldr w8,[x1]; cmp w8,#0x3e8; b.ls` |
| 7 | `0xfffffff008d0309c` | `0xfffffff008d39c30` | `user_get_histogram(void*,u64)` | StructIStructO, count0=8 | **closed**: qword → `IOMemoryDescriptor` in client's own task |
| 8 | `0xfffffff008d03340` | `0xfffffff008d39ed4` | `user_get_iosaDiag(void*,u64)` | StructIStructO, count0=8 | **closed**: `cmp x2,#8`; len device-derived |
| 9 | `0xfffffff008d03420` | `0xfffffff008d39fb4` | `user_get_estimation(TransformEstimationData*,u64)` | StructIStructO, count0=0x10 | **closed**: `cmp x2,#0x10`; 2 descriptors |
| 10 | `0xfffffff008d035ec` | `0xfffffff008d3a180` | `user_set_client_property(IOSurfaceAcceleratorClientProperty*,u64)` | StructIStructO, count0=0x18 | **closed**: `cmp x2,#0x18`; `ldr w8,[x1]; cmp w8,#4; b.lo`; 16-byte copy in-bounds |
| 11 | `0xfffffff008d03690` | `0xfffffff008d3a220` | `user_get_capabilities(void*,u64*)` | ScalarIStructO, count1=0xffffffff (variable) | **closed**: see §4 |

Every A→B pair differs only by a **+8-byte client-object field shift**
(`[x0,#0x15c]`→`[x0,#0x164]`, `[x0,#0x160]`→`[x0,#0x168]`, `+0x148`→`+0x150`,
`+0x158`→`+0x160`) or is byte-identical; **no size check changed** (e.g. sel 1
keeps `cmp x2,#0x1b0` on both builds). The only functional change is sel 11 (§4).

---

## 4. sel 11 `user_get_capabilities` — the one user-length copy — [O]

This is the only handler where a user-supplied **length** reaches a write.

**A (24A446):**
```
0x8d036b4  ldr  x22, [x2]        ; x22 = *structureOutputSize  (client-declared)
0x8d036b8  cmp  x22, #0x299
0x8d036bc  b.lo 0x8d036cc
0x8d036c0  sub  x1, x22, #0x298
0x8d036c4  add  x0, x20, #0x298  ; x20 = x1 = structureOutput buffer
0x8d036c8  bl   0x8dee8a8        ; bzero(buf+0x298, size-0x298)
0x8d036dc  cmp  x22, #0x298
0x8d036e4  csel x21, x22, x8(0x298), lo
0x8d036f0  bl   0x8dee988        ; memcpy(buf, props, min(size,0x298))
0x8d036f4  str  x21, [x19]       ; *structureOutputSize = min(size,0x298)
```
**B (24B119):**
```
0x8d3a240  ldr  x20, [x2]
0x8d3a244  cmp  x20, #0x299
0x8d3a248  b.lo 0x8d3a254
0x8d3a24c  mov  w20, #0x298      ; clamp to 0x298, NO memset
0x8d3a268  mov  x2, x20
0x8d3a26c  bl   0x8e256f0        ; memcpy(buf, props, size)
```

The two callees in A are core-kernel helpers: `0x8dee8a8 → 0xfffffff00aa84ee0`
(a **bzero/memset**: `mov x2,x1; eor x1,x1,x1; … stp x1,x1`), and
`0x8dee988 → 0xfffffff00aa84d30` (a **memmove**: `sub x3,x0,x1; cmp x3,x2` overlap
check). So in A the length `size-0x298` drives a `bzero`.

**Why it is not an OOB.** `x1` is the framework's `io_struct_inband_t` output
buffer and `*x2` is `structureOutputSize`. The `io_struct_inband_t` type is
`array[*:4096] of char` (XNU `osfmk/device/device.defs:96`, cap `0x1000`), and the
MIG server stub `_Xio_connect_method_scalarI_structureO` **clamps the count to
0x1000** before it reaches the handler:
```
0xfffffff00a375934  mov  w8, #0x1000
0xfffffff00a375940  ldr  w9, [x23, #0x10]   ; client's declared output count
0xfffffff00a375944  cmp  w9, #1, lsl #12
0xfffffff00a375948  csel w8, w9, w8, lo      ; w8 = min(client, 0x1000)
0xfffffff00a37594c  str  w8, [x20]
```
So `size ≤ 0x1000`, and `memset(output+0x298, size-0x298)` writes at most the
last byte of the `output+0x1000` boundary — **in-bounds**. B removes the
variable-size behaviour (hardcodes `0x298`), which is a contract change, **not a
bound added to fix an OOB** (A was already in-bounds).

---

## 5. Cross-build: does 27.2 add the bound 27.0.1 lacks? — [O]

`lab/kc/kds_b119.py --kext AppleM2ScalerCSCDriver` (alignment on normalized
mnemonic+operand signatures over both builds):

```
com.apple.driver.AppleM2ScalerCSCDriver  fnsA=10262 fnsB=10276 cand=38 +ub=4
=== 0 candidate functions with newly-added unsigned bounds ===
```

38 changed functions, all keyed on **store** signals (the `+0x138`/`+0x88`/`+0x534`
state-flag stores) except two large merge artifacts (ratio 0.07–0.27). The 4
`+ub` lines sit inside the ratio-0.066/0.121 merge artifacts (two functions
shifted by relink), not on any handler. **No M2Scaler handler gained an unsigned
bound in B.** The one real A→B delta on this kext is the client-close lifetime
change (`clientClose` `0x8d0203c`→`0x8d38bc8`: B adds `strb w8,[x0,#0x138]` and
moves the scheduler `+0x138`→`+0x140`), i.e. the CVE-2026-43655 teardown fix —
a UAF lifetime change, not an OOB bound (and its async transport is
unreachable from uid 501 per the standing `scaler_uaf_*` results).

---

## 6. The closure scan (fresh re-run) — [O]

`selmap_vcall_audit.py lab/kc/kernel-24A446.decompressed` (roots = all 114
handlers, 10 kexts):

```
root handlers     : 114
closure functions : 571
stores            : 2803
register-indexed  : 75
```

The 75 register-indexed stores: **22 in AppleM2ScalerCSCDriver, 50 in
IOGPUFamily, 3 in IOSurface** — the same three kexts as the prior pass (the
updated tool now lists the `uxtw`-indexed IOGPU group-add loops too). None is
indexed by `structureInput`:

* **sel 6 depth** (`user_kernel_tests` → `testStress` `0x8cf754c` →
  `lookupSurfaces` `0x8cf7934`): the loop `str x0,[x19,x26,lsl#3]` runs
  `count` = the input's first word, and the handler gates `count ≤ 0x3e8`; the
  destination is a `0x1f40`-byte stack array (`sub sp,sp,#0x2000; memset
  sp+0xb8,0x1f40`), i.e. exactly `0x3e8` qwords. Input read `[x23,i*4]`,
  `i<0x3e8` → offset ≤ `0xfa0` < input size `0xfa8`. **Exactly bounded.**
* **sel 1 depth** (`transform_surface` → `checkCustomFilterBin`, `gatherOptions`,
  `IosaPipe::initializeExchange`, `setDimensionsProper`,
  `initializeScalingRatioLimits`, `initPipeForTransform`): the 15 unique sites are
  constant-trip (2–8) or the Hal-field bitset index, per `T-ACCEL-TABLE`; the
  sel-6/sel-1 sets here are the same shapes.
* **IOGPU / IOSurface** (not app-reachable) all `uxtw`/masked loops bounded by
  `cmp #0x101`, a decrementing counter, or `& 7`.

**No store in the 571-function closure is indexed by `structureInput` without a
dominating bound.**

---

## 7. Ranked shortlist — [O]

| # | handler (A) | kext / class / selector | user-controlled value | guard on A | guard on B | verdict |
|---:|---|---|---|---|---|---|
| 1 | `0xfffffff008d03690` | AppleM2ScalerCSCDriver / IOSurfaceAcceleratorClient / sel 11 `user_get_capabilities` | `*structureOutputSize` (≤ 0x1000) → `bzero(output+0x298, size-0x298)` | framework MIG clamp `min(count,0x1000)` | memset removed, hardcoded 0x298 | **in-bounds (negative)** — clamped to the 4 KB inband buffer |
| 2 | `0xfffffff008d03248` | … / sel 6 `user_kernel_tests` | input word 0 → loop count in `testStress`/`lookupSurfaces` | `cmp x2,#0xfa8` (input) + `cmp w8,#0x3e8` (count) + 0x1f40 array | same | **in-bounds (negative)** — count ≤ array capacity |
| 3 | `0xfffffff008d02b18` | … / sel 1 `user_transform_surface` | input size (must be 0x1b0); deep struct fields | `cmp x2,#0x1b0`; deep stores constant-trip | same | **closed** (exact-size gate) |
| 4 | `0xfffffff008d035ec` | … / sel 10 `user_set_client_property` | input word (< 4) | `cmp x2,#0x18`; `cmp w8,#4; b.lo` | same | **closed** |
| 5 | `0xfffffff008d03340` | … / sel 8 `user_get_iosaDiag` | input qword (addr) | `cmp x2,#8`; own-task descriptor | same | **closed** |
| 6 | `0xfffffff008d03420` | … / sel 9 `user_get_estimation` | 2 input qwords (addr) | `cmp x2,#0x10`; own-task descriptors | same | **closed** |
| 7 | `0xfffffff008d0309c` | … / sel 7 `user_get_histogram` | input qword (addr) | own-task descriptor; len device field | same | **closed** |
| 8 | `0xfffffff008d03038` | … / sel 4 `user_set_filter` | — | `cbz x1/x2` | same | **closed** (no user size) |
| 9 | `0xfffffff008d02fd8` | … / sel 5 `user_get_iosurfaceaccelerator_id` | — | writes u32 scalar-out | same | **closed** |
| 10 | `0xfffffff008d0329c` | … / sel 0 `user_capture_surface` | — | — | — | **closed** (`kIOReturnUnsupported`) |
| 11 | `0xfffffff008d032ac` | … / sel 2 `user_abort_copies` | — | — | — | **closed** (`kIOReturnUnsupported`) |
| 12 | `0xfffffff008d032bc` | … / sel 3 `user_abort_captures` | — | — | — | **closed** (`kIOReturnUnsupported`) |

No `real primitive`, no `OOB read`; the only OOB-shaped candidate (#1) is closed
by the framework clamp. `cannot-determine` was not required.

---

## 8. Checked and cleared — [O]

* Enumerated all 14 maps / 142 slots / **114 distinct handlers** across 10 kexts.
* Classified the **86 census-blind handlers** by owning kext; established **74 are
  not app-reachable** (Actuator 9, Multitouch 12, AppleSMC 3, DiskImages 2,
  FairPlayIOKit 21, IOAudio2 17, IOStream 10) against the on-device svcscan.
* Disassembled the **12 app-reachable handlers on both builds**; all size gates
  identical A→B (only a +8 client-field shift).
* `kds_b119` guard-diff over M2Scaler: **0 functions with a newly-added unsigned
  bound**; the only functional delta is the CVE-2026-43655 close-lifetime change.
* sel 0/2/3 return `kIOReturnUnsupported` (0xe00002c7) — stubs.
* sel 1/4/5/6/7/8/9/10 pin their structure size to an exact constant.
* sel 6 `testStress`/`lookupSurfaces` loops bounded by `cmp w8,#0x3e8` + a
  `0x1f40`-byte array (count ≤ capacity).
* sel 11 user-length `bzero` bounded by the MIG `0x1000` clamp (verified in the
  `_Xio_connect_method_scalarI_structureO` stub).
* Getters (sel 7/8/9) build `IOMemoryDescriptor::withAddressRange` in the
  client's **own** task (`client+0x130`) → a kernel address cannot be read.
* Fresh `selmap_vcall_audit` re-run: 571-fn closure, **75 register-indexed
  stores, none indexed by `structureInput`**.

## 9. Unverified / boundaries — [O]

* The **74 non-app-reachable** handlers were enumerated but not deep-audited
  (out of scope: no app can open their classes).
* The M2Scaler **deep closure (242 fns)** is carried from `T-ACCEL-TABLE` /
  `T-ACCEL-VCALL`; this pass re-verified the 12 handler entries, the
  `testStress`/`lookupSurfaces` loops, and `get_capabilities`, but did not
  re-derive every one of the 242 functions' bounds.
* The per-selector **x1/x2 binding** is derived from the XNU `IOExternalMethod`
  struct + the map's `count0/count1` fields + the shim source, not from a device
  trace; the earlier device probe (`scalerprobe`) reached sel 10/11 and sel 1
  returned `0xe00002f0`, consistent with the sizes here.
* Whether a **per-selector** gate (beyond class-open) exists was not re-tested on
  the device this pass; the map carries no per-selector entitlement field.
* The M2Scaler async transport (CVE-2026-43655 path) was not re-tested here;
  standing lab result: `getAsyncTargetAndMethodForIndex` is not overridden →
  `kIOReturnUnsupported`, and the stale-op release is PAC-closed.
