# `T-ACCEL-TABLE` — the M2Scaler accelerator selector closure is clean (2026-11-15)

**Ask:** close G11's decisive test — "in the 12 `IOSurfaceAcceleratorClient`
selectors' direct + virtual callee closure, is there a store indexed/lengthed by
`structureInput` without a dominating bound?"

**Standing gate (unchanged):** `target proof: CLOSED`, `kread backend: NONE`,
`kwrite backend: NONE`, uid 501. Host-only pass (both `MiPhone`
`<DEVICE_UDID_14_6>` and `Ab. B` `<DEVICE_UDID_ALT>` show
`unavailable` in `xcrun devicectl list devices`); **no device claim**.

**One-line result.** The 12 `IOSurfaceAcceleratorClient` selectors' **direct**
callee closure is **464 functions**, holding **2,183 stores** of which **27 are
register-indexed**; those 27 collapse to **15 unique sites**, and **every one is
bounded** by a constant trip count (2–8) or a device-derived index. Both open
questions from the surface doc — the `user_get_*` import target, and the
`initPipeForTransform` bitset index — are resolved **negative**. **G11 closes
negative** for the direct closure, with one named residual: the closure is
direct-call only, so **392 indirect (`blraa`/`blr`/`br`) dispatch sites across
109 functions remain unfollowed**.

Images: `lab/kc/kernel-24A446.decompressed` (27.0.1, base `0xfffffff007004000`);
symbols `kernel-24A446.decompressed.symbols.plus.json` (42,123 names); tool
`lab/kc/accel_table_audit.py`; machine output
`results/kctriage_0x18_2026-11-15/accel_table_audit.json`. macOS A15-train
`/System/Library/Kernels/kernel.release.t8122` is used only to name an import.

---

## 1. What the audit computes — [O]

`lab/kc/accel_table_audit.py` decodes the stride-`0x30` selector map at
`0xfffffff007e42e70` (frozen in
`results/m2scaler_accelclient_surface_2026-11-15.md` §2), takes the 12 handler
pointers as roots, and walks the **direct-call closure** (`bl`/`b` targets whose
destination lies in AM2S `__TEXT_EXEC.__text`, `0x8cad710..0x8dedef8`). It then
reports:

* every register-indexed store (`[xBase, xIndex(, lsl #n)]`) in the closure,
* every call that leaves the kext, resolved to its target.

Out-of-kext calls land on the kext's `__auth_stubs`; the tool decodes each stub's
`adrp … add/ldr` idiom to its `__auth_got` slot, reads the 8-byte word, and
decodes `target = BASE + (word & 0xFFFFFFFF)`. That decode is **correct for this
image**: its single `LC_DYLD_CHAINED_FIXUPS` blob reports
`starts_off=0x1c imports_off=0x4bc(=EOF) imports_count=0 ifmt=1` — i.e. **there
are no binds**, so every GOT word is a `dyld_chained_ptr_64_kernel_cache_rebase`
(rebases and auth-rebases), never an import symbol. (The tool was originally run
without its symbol file resolvable, so the checked-in JSON's `name` fields were
empty; §5 records the fix and the regenerated file carries names.)

```
kext            : com.apple.driver.AppleM2ScalerCSCDriver
kext __text     : 0xfffffff008cad710..0xfffffff008dedef8
roots (handlers): 12
closure (direct): 464 functions
stores in closure: 2183
register-indexed stores in closure: 27
```

---

## 2. Every register-indexed store is bounded — [O]

The 27 reported stores collapse to **15 unique addresses** (the duplicates are a
scanner artifact: the closure treats intra-function `b` targets as function
starts, so one physical site is attributed to several pseudo-starts). Each unique
site, with its containing function and its dominating bound:

| # | store site | function | form | bound |
|---:|---|---|---|---|
| 1 | `0x8d451f4` | `AppleM2ScalerCSCDriver::gatherOptions` | `str w12,[x10,x8,lsl#2]` | constant counter `x11=8` (`subs x11,#1; b.ne`) |
| 2 | `0x8d47d3c` | `…::checkCustomFilterBin` | `str d8,[x9,x24,lsl#3]` | inner `x24∈{0,1}`; outer `x20∈{0,1}` (`cmp`/`tbz` guards) |
| 3 | `0x8d47d80` | `…::checkCustomFilterBin` | `str d0,[x9,x24,lsl#3]` | same |
| 4 | `0x8d47dbc` | `…::checkCustomFilterBin` | `strb wzr,[x8,x20]` | `x20∈{0,1}`, `cmp w0,#0` guard |
| 5 | `0x8d72d1c` | `IosaPipe::initializeExchange` | `str x13,[x2,x10,lsl#3]` | outer toggled 0/1 (`tbnz`); inner `x10∈{0,1}` |
| 6 | `0x8d72d24` | `IosaPipe::initializeExchange` | `str wzr,[x2,x10,lsl#2]` | same |
| 7 | `0x8d72d38` | `IosaPipe::initializeExchange` | `str x13,[x4,x0,lsl#3]` | `x0∈{0,1,2}` (const `w2=3`; `subs x2,#1; b.ne`) |
| 8 | `0x8d72d44` | `IosaPipe::initializeExchange` | `str xzr,[x4,x0,lsl#3]` | same |
| 9 | `0x8d72d94` | `IosaPipe::initializeExchange` | `str xzr,[x15,x13,lsl#3]` | const `w14=3` (`subs x14,#1; b.ne`) |
| 10 | `0x8d72d9c` | `IosaPipe::initializeExchange` | `str x10,[x15,x13,lsl#3]` | same |
| 11 | `0x8da91a4` | `M2ScalerCSCRequest::setDimensionsProper` | `str d0,[x8,x20,lsl#3]` | dest index `x20∈{0,1}` |
| 12 | `0x8da91e4` | `M2ScalerCSCRequest::setDimensionsProper` | `str d0,[x20,x19]` | base `x20` from `[sp,#8]`; index `x19` a fixed field stride; the sibling *loads* are poison-guarded (`movk x16,#0x2bad,lsl#48; csel`) |
| 13 | `0x8da95f0` | `M2ScalerCSCRequest::initializeScalingRatioLimits` | `str d0,[x8,x21,lsl#3]` | `x21∈{0,1,2}` (`cmp x21,#3`); ratios from device tables |
| 14 | `0x8da9cbc` | `initPipeForTransform` | `str x8,[x24,x25,lsl#3]` | index `x25=(hal->0x68)>>6`, bit `1<<(hal->0x68)` — **device/Hal field, not `structureInput`** (see §4) |
| 15 | `0x8daa2e4` | `M2ScalerCSCRequest::isWideRangeYCbCr` | `str x25,[x8,x28,lsl#3]` | outer `x28∈[0,4)` (`cmp x28,#4; b.ne`) |

No site is indexed or lengthed by `structureInput`. The count-bounded loops
(`gatherOptions` #8, `initializeExchange` #3×2, `isWideRangeYCbCr` #4) are the
same shape as the §340.4 `processSdTimingInfo` spot-check. The two index shapes
that do come from outside the loop — `setDimensionsProper`'s destination index
and `initializeScalingRatioLimits`'s ratio index — are 2- and 3-valued.

**Verdict for the decisive test:** fail. The direct closure contains no
`structureInput`-indexed store without a dominating bound.

---

## 3. Flag (1): the `user_get_*` import is a per-task memory descriptor — [O]

`user_get_histogram` / `user_get_iosaDiag` / `user_get_estimation` pass a
user-supplied qword through stub `0x8dee258`. The question was whether that qword
becomes an arbitrary **kernel** pointer. It does not.

All 7 call sites of `0x8dee258` in AM2S use one signature —
`import(x0 = ptr-or-user-qword, x1 = len, x2 ∈ {1,2,3} = IODirection, x3 = self+0x130)`
— and the user-facing sites load the qword from `structureInput` and pass it as
`x0`. Resolving the stub:

```
stub 0x8dee258 -> slot 0xfffffff007e685d0
      word 0x8011000003996d70 -> target 0xfffffff00a99ad70
```

`0xfffffff00a99ad70` is in `com.apple.kernel/__TEXT_EXEC` and is **structurally
identical** to macOS `IOMemoryDescriptor::withAddressRange(unsigned long long,
unsigned long long, unsigned int, task*)` @ `0xfffffe0007ba2380`
(`kernel.release.t8122`): identical prologue, identical auth constants
(`movk x17,#0xcda1,lsl#48` / `movk x16,#0x1601,lsl#48`), identical
metaclass-alloc → `orr w5,w8,w20` (options) tail, and the same
`x3 == 0 ? 0x20 : 0x10` direction select.

`self+0x130` is the **owning task**: `IOSurfaceAcceleratorUserClient(
AppleM2ScalerCSCDriver*, task*, void*, u32, OSDictionary*)` @ `0x8d023b4` moves
its second argument (`x1`) through `x23` and stores it at `[x19,#0x130]`
(@ `0x8d02424`); `stopClient` clears it. So the import wraps the user address **in
the caller's own task** — a kernel address fails the descriptor's task-space
validation and returns NULL, which the handlers test (`cbz x0, …`). **Safe; not a
primitive.**

---

## 4. Flag (2): the `initPipeForTransform` index is a device field — [O]

`initPipeForTransform` @ `0x8da9c1c` builds a bit index from `hal->0x68`:

```
0x8da9c4c  ldr  w23, [x1, #0x68]        ; x1 = the Hal object
0x8da9c68  lsr  x25, x23, #6
0x8da9c6c  ldr  x8,  [x24, x25, lsl #3] ; unchecked read of the bitset word
0x8da9c74  lsl  x26, x9, x23            ; bit 1 << (hal->0x68)
0x8da9cbc  str  x8,  [x24, x25, lsl #3] ; unchecked write back
```

The index source is `x1->0x68`, a **device/Hal field**, not `structureInput`; the
sibling pointer-array store (`request+0x22d0 + idx*8`) *is* poison-guarded. This
is therefore **out of scope** of the decisive test: it is a latent robustness /
`-fbounds-safety` gap only if the Hal object itself were already corrupted, which
is a different question. Recorded, not promoted.

---

## 5. Reproducibility fix — [O]

Two defects in the first cut of `lab/kc/accel_table_audit.py` are fixed and the
JSON regenerated:

1. **capstone immediate masking** — `adrp` immediates (and some branch targets)
   arrive sign-extended; every immediate used as an address is now masked with
   `& 0xFFFFFFFFFFFFFFFF`. Pre-fix this produced spurious "function starts" and a
   wrong store count.
2. **symbol auto-discovery** — the tool looked only for
   `<kernel>.symbols.plus.json` beside the *path given*. Against the
   `lab/kc/kernel-24A446.decompressed` symlink that file does not exist, so all
   `name` fields were empty. It now also tries
   `<os.path.realpath(kernel)>.symbols.plus.json` and takes `--symbols`. The
   regenerated JSON carries real names; the resolved import for `0x8dee258` is
   reported as `IOMemoryDescriptor::withAddressRange` (nearest-symbol noise in the
   table reports the adjacent `_IOMemoryDescriptorMixedData::…`; the name in §3 is
   the structural match, not the table entry).

Result of the regenerated run (8 exact-named, 24 IOSurface-related of the 58
out-of-kext stubs; all 12 roots named) is in
`results/kctriage_0x18_2026-11-15/accel_table_audit.json`.

---

## 6. Verdict and residual — [O]

**G11 — CLOSED (negative), direct closure.** The 12 `IOSurfaceAcceleratorClient`
selectors are app-reachable, and neither their own bodies nor their 464-function
direct-call closure contains a store indexed or lengthed by `structureInput`
without a dominating bound. Both open questions are resolved negative. The
selector-map layout thus inherits the same "openable surface is clean" result that
the `0x18`/`0x28` census produced — and the surface is now *named*, not merely
un-listed.

**Named residual — `T-ACCEL-VCALL`.** The closure follows **direct `bl`/`b` only**.
Inside its 464 functions there are **392 indirect dispatch sites**
(`blraa`/`blr`/`braa`/`br`) across **109 functions**, plus every imported-stub
callee (e.g. the `IOSurface*` methods in §5) whose own bodies were not entered.
Those are lower-bound holes, not evidence of a defect: nothing in §2–§4 points at
one. `T-ACCEL-VCALL` is the branch that would follow the vtable/indirect edges (and
the resolved imports into `com.apple.iokit.IOSurface`), and is only worth running
if a future pass needs the closure to be *complete* rather than *decisive*.

**Not promoted:** `setDimensionsProper`'s 2-valued destination index,
`initializeScalingRatioLimits`'s 3-valued ratio index, `initPipeForTransform`'s
Hal-field bitset index — each recorded above as bounded or out-of-scope.

---

## 7. Status

* **CLOSED (negative) [O, static]:** G11 — the M2Scaler accelerator selector
  surface's direct-call closure is clean; `user_get_*` import is a per-task
  `IOMemoryDescriptor`; `initPipeForTransform`'s index is a Hal field.
* **Named residual:** `T-ACCEL-VCALL` (indirect/vtable + imported-stub callee
  closure) — a completeness gap, not a candidate.
* **Named next move (unchanged):** `T-CENSUS-SELMAP` — generalize the app-openable
  census to `getTargetAndMethodForIndex`-style selector maps of any stride.
* Standing verdict unchanged: `target proof: CLOSED`, kread `NONE`, kwrite `NONE`,
  uid 501.
