# Pointer-bearing UAF sweep — app-openable kexts (iPhone17,5 / `24A446`)


## 1. Why this class matters

The data-only sweep (`results/do_free_without_invalidate_sweep_24A446_2026-12-09.md`) is
capped: a data-only victim holds no pointers, so a reclaim only chooses its *data*.
A **pointer-bearing** victim is different — a typed object that still points at a
freed pointer-bearing object, and dereferences through it, hands control of a
kernel pointer (classic UAF → PC control). This sweep searches exactly that: a free
that leaves a surviving container's pointer field live.

## 2. Method [O]

Scope: the 9 kexts behind the live openable services — `AppleH16ANEInterface`,
`AGXG17P`, `AppleM2ScalerCSCDriver`, `AppleJPEGDriver`, `AppleSEPKeyStore`,
`IOSurface`, `IOHIDFamily`, `AppleSPU`, `AppleMobileDispH17P-DCP`. Every view with
`KT_DATA_ONLY` clear (`flags & 8 == 0`) → **1900 views** (817 distinct signatures).

For each `kalloc_type_view` VA, find every `adrp`+`add` reference image-wide, then
for the call that follows:

1. **Reaching definition** of the freed pointer (`x1`, else `x0`): walk writers
   backwards (union-find over `mov` aliases) and accept it only if the def is a
   plain `ldr xN,[base,#off]`. This rejects ALLOC sites (def is `adrp`) and
   `ldr xN,[xN]` RAII-reload sites.
2. **Invalidate test**: any store to `[base, off-8..off]` anywhere in the function
   (covers `str xzr`, `stp`, and pointer replacement).
3. **Base-freed test**: another call to the same wrapper whose `x0`/`x1` reaching
   def is base itself (`mov xN,base`) or loads from base → the container is freed
   in context (destructor).
4. **Destructor-vtable test**: a `pacda`-signed pointer stored at `[basegrp]`.

Classify: INVALIDATED / BASE_FREED / DESTRUCTOR_VTABLE / LIVE.

Capstone quirk handled: `adrp`'s immediate is a **signed** 64-bit value; mask with
`& 0xffffffffffffffff` before comparing to a view VA (an unsigned compare silently
matches nothing — this bit the first index build).

## 3. Results [O]

| discipline | sites |
| --- | --- |
| NO_PTR_SRC (def not a plain load: alloc, virtual dispatch, RAII reload) | 1496 |
| INVALIDATED (field rewritten before/after the free) | 102 |
| BASE_FREED (destructor: container freed in-function) | 1 |
| DESTRUCTOR_VTABLE | 1 |
| LIVE — reviewed by hand | 3 (size>0) |
| **classified total** | **1641** (1900 views; 348 have no `adrp`+`add` ref) |

### The 3 size>0 LIVE candidates — all non-primitive [O]

| type (kext) | size | site | disposition |
| --- | --- | --- | --- |
| `RtANEOperationDescriptionPrivate` (ANE) | `0x60` | `0x8ca2934` | **destructor** of `RtANEOperationDescription` |
| `RtANEOperationDescriptionPrivate` (ANE) | `0x60` | `0x8ca29e8` | **destructor** (twin) |
| `AnchorEvent` (IOHIDFamily) | `0x20` | `0xa0e76f4` | **linked-list drain** (not a field free) |

Destructor tell (`0x8ca2934`, `0x8ca29e8`):
```
adrp x16,#0x7fec000; add x16,#0x9f0; add x16,#0x10
mov  x17,x0; movk x17,#0x4e5,lsl#48
pacda x16,x17; str x16,[x0]        ; install class vtable  (this = x0)
ldr  x20,[x0,#0x70]                ; owned member
ldr  x1,[x20,#0x40]; ldr w8,[x20,#0x38]; lsl x2,w8,#2; bl <free-array>
bl   kfree_type(view 0x7ffc170, x20)   ; free member — no clear, but *this* is being destroyed
```
`x20` (`[this+0x70]`) is unzeroed because `this` is a dying object. Not a live reuse.

`AnchorEvent` (`0xa0e76f4`): `ldr x1,[x0,#0x98]; cbz; ldr x22,[x1]; … bl 0xa14b1d0`
in a loop — a **linked-list walk** (the view at `0xa0e76f4`'s `adrp` is the helper's
constant), not a `kfree_type` of the field. Not a primitive.

### Excluded noise classes
- `size=0x0` entries (`_Tp`, `T`, `hdr_ty.MutableWeight`, `ZinComputeProgramInitInfo`,
  `IOMemoryDescriptor*`) — var/template view records, not fixed `kalloc_type`
  allocations; filtered by `size>0`.
- `ldr x0,[x0]; bl` C++ `operator delete` reaching through a reloaded register —
  routed to NO_PTR_SRC once the reaching-def walk stops at any writer.

## 4. Verdict [O]

Across all 1900 pointer-bearing views in the app-openable kexts (1641 classified
free sites): every free either **invalidates its source field** (102), is a
**destructor** freeing an owned member in destruction context (2 ANE + 1
BASE_FREED + 1 DESTRUCTOR_VTABLE), has **no plain-load pointer source** (1496:
alloc / virtual dispatch / RAII), or is a **list walk** (1). **No site leaves a
live, subsequently-dereferenced pointer in a surviving pointer-bearing object.**

Condition 1 is **unmet** for the pointer-bearing app-reachable class, matching the
data-only class. Objective verdict unchanged: `kread backend: NONE`,
`kwrite backend: NONE`, uid 501.

### Limitations (bounded claim)
- A free reached via a `mov x1,xN` intermediary, via `x2/x3`, or via an indirect
  vtable call is routed to NO_PTR_SRC and **not** judged — this count is a lower
  bound on the checked set, not proof of total absence.
- Destructor detection covers `mov`/`ldr`-from-base and `pacda`-at-`[x0]`; a
  destructor that reaches its container free indirectly may still be listed LIVE.
  The 3 size>0 LIVE results were all resolved by hand and are non-primitive.


## 5. Extension — 13-kext scope + mov-hop walker (2026-12-09) [O]

Scope widened to the **13** kexts (the 9 openable + `AppleH16CameraInterface`,
`IOGPUFamily`, `AppleLockdownMode`, `IOSkywalkFamily`), and the reaching-def walker
taught to follow `mov`-hop chains, handle `ldp` pair loads, trace from the **call
index** (a `mov x1,xN` between `adrp` and the call was previously missed), and
recognise a destructor prologue (`pacda`-signed store at `[this]`).

```
views (13 kexts, size>0): 1426 | no-ref: 301
classified sites: 1038 | discipline: {'NO_PTR_SRC': 962, 'INVALIDATED': 42,
                                      'LIVE': 9, 'BASE_FREED(destructor)': 19,
                                      'DESTRUCTOR_PROLOGUE': 6}
```

The two ANE `RtANEOperationDescriptionPrivate` destructors are now caught
(`DESTRUCTOR_PROLOGUE`). All **9** remaining LIVE sites were disassembled and are
**benign / mis-modelled**, none a free-without-invalidate:

| type (kext) | size | site | disposition |
| --- | --- | --- | --- |
| `struct events_entry_s` (AppleSEPKeyStore) | 0x60 | `0x95b7a38` | `bl 0x95f450c` consumes `[x19,#0x1a0]` (a **lock**), not a freed object |
| `T` (ANE) | 0x108 | `0x8ca86a8` | **sub-object helper** `bl 0x8ca83f8`, then a view reload — not a field free |
| `StatsEntry` (ANE) | 0x18 | `0x8d38bfc` / `0x8d38c7c` | **list-node unlink** — holder `[x19,#0x10]` *is* rewritten to the next node (`str x8,[x19,#0x10]`); analyzer mis-sourced the node as base |
| `T` (ANE) | 0x10 | `0x8c9ebe8` / `0x8c9ed80` / `0x8c9f6a8` | free of a **stack-held** node pointer (`ldr x1,[sp,#8]`, filled by `bl 0x8c9ec6c`); frame-local, no external survivability |
| `AsyncReportEntry` (IOHIDFamily) | 0x50 | `0xa0dc0c0` | passes container `x21` (`mov x1,x21`) to helper `0xa14b1d0`; no field free |
| `AnchorEvent` (IOHIDFamily) | 0x20 | `0xa0e76f4` | linked-list **drain** |

The 4 **excluded** kexts contribute **zero** LIVE sites.

### Why the residual is modelling noise, not a lead
The remaining mis-classifications are all patterns a field-level store test cannot
distinguish: **locks** (a lock pointer consumed out of a field), **list unlinks**
(the field is rewritten to the *next* node, so the correct invalidate is on the
*holder*, not the freed node), **sub-object destructors**, and **stack-temp
frees**. Each requires semantic knowledge of the call target. None leaves a live
pointer in a surviving externally-reachable object.

### Verdict (extended)
Condition 1 remains **unmet** across 13 kexts / 1426 pointer-bearing views / 1038
sites. Objective unchanged: `kread backend: NONE`, `kwrite backend: NONE`, uid 501.

## 6. Image-wide extension — all 293 kexts (2026-12-09) [O]

Ran `lab/kc/pb_uaf_sweep.py all` over the entire image.

```
views (size>0): 7413 | no-ref: 1738
classified sites: 5492 | {'NO_PTR_SRC': 5192, 'INVALIDATED': 221, 'LIVE': 32,
                          'BASE_FREED': 39, 'DESTRUCTOR_PROLOGUE': 8}
```

**32 LIVE across 16 kexts.** The app-openable-service subset (★) is exactly the 9
already triaged in §3/§5 (`AppleH16ANEInterface` 6, `IOHIDFamily` 2,
`AppleSEPKeyStore` 1). The other 23 are in kexts with **no openable IOKit
service** (checked against the 17 OPENABLE rows in
`results/app_reachability_census_24A446_2026-12-09.md`); three of them
(`filesystems.apfs`, `filesystems.tmpfs`, `security.sandbox`) are reachable from
an app only via **file/syscall** paths, not IOKit.

Every one of the 23 was disassembled and is structurally benign:

| class | evidence | sites |
| --- | --- | --- |
| **doubly-linked list removal** | both neighbours rewired (`str xN,[prev,#8]` + `str prev,[next]`) *before* the free | apfs `0xa9b4624`; `IOACIPCFamily` `0x9dee228`/`0x9dee410`/`0x9e1c910` |
| **atomic-swap invalidate** | `swpa xzr,x20,[x8]` zeroes the holder and frees the old value | apfs `obj_mem_mgr_t` `0xa99c028` |
| **destructor / array-free loop** | `ldr x21,[base,idx,lsl#3]` loops, or a teardown that frees owned members then the object | `IOMobileGraphicsFamily` ×2, `security.sandbox`, `tmpfs` `0xab5d690`, `AppleDialogPMU` `0xa3f02c`, `AppleAVE2` ×4, `AppleAOPAudio` ×2 |
| **view-direct dispatch / closure install** | `pacda`+`stp [x0]` closure prologue, or the view is passed straight to a per-kext helper | `AppleAVD` ×3, `AppleHapticsSupportLEAP` ×2, `AppleFirmwareKit`, `kext.AppleMatch` |

No site leaves a live, subsequently-dereferenced pointer in a surviving object.
Notably, the frees that *do* leave a field unzeroed are all followed by
**structural unlinking** or an **atomic exchange** — deliberate discipline, not a
latent UAF.

### Verdict (image-wide) 
Condition 1 is **unmet image-wide** (7413 pointer-bearing views, 5492 classified
sites, 32 LIVE — all non-primitive). Objective unchanged:
`kread backend: NONE`, `kwrite backend: NONE`, uid 501.

## 7. Index-independent free-site census — closes the alloc-indexed blind spot (2026-12-10) [O]

Sections 3/5/6 are **alloc-indexed**: they walk `kalloc_type` view references and
check the free discipline in the *same function*. That model is blind, by
construction, to a free that lives in a different function from its alloc — the
factory/destructor split. This section enumerates frees **by call target**, which
is independent of the zone map and of the alloc site.

Tool: `lab/kc/free_site_census.py`. For every `bl`/`braa` in the 13 kexts it
resolves the callee through the `__auth_stubs` ptable
(`adrp x17; add x17; ldr x16,[x17]; braa x16,x17` → slot VA → `BASE+(q&0xffffffff)`)
to its final impl, classifies the impl FREE iff its body reads `[x0,#0x28]` and
tests `#0x8000` (i.e. `kfree_type_impl`), then feeds each FREE site to the
register-aware `pb_uaf_sweep.analyze()` discipline classifier.

```
census typed-free sites (13 kexts): 331
discipline histogram: {'NO_PTR_SRC': 225, 'INVALIDATED': 61, 'LIVE': 16,
                       'BASE_FREED(destructor)': 21, 'DESTRUCTOR_PROLOGUE': 8}
```

### 7a. The alloc-indexed blind spot, measured
`pb_uaf_sweep all` at 13 kexts analysed **1038** sites but only the functions that
contain a view-alloc. Cross-referencing the census's free-site **functions**
against the functions `pb_uaf_sweep` actually analysed exposes **53 free-only
functions** (functions with a typed free and **no** in-function view alloc) that
the alloc-indexed model never examined — e.g. ANE `0x8c624b0`, `0x8c62904`,
`0x8c62a28`, `0x8c63d80`, `0x8c63ff4`, `0x8cca948`, `0x8ccb674`; IOSurface
`0xa3584d8`, `0xa367540`, `0xa36c228`, `0xa36ede8`, `0xa37ad60`; IOGPUFamily ×6;
LockdownMode ×5; M2Scaler ×10. This is a real coverage bound on the §3/§5/§6
negative, not a new lead.

### 7b. Every LIVE site is a container teardown
Re-running the discipline classifier over all **331** census free sites yields
**16 LIVE**. All 16 hand-resolved to benign teardown shapes:

| group | sites | disposition |
| --- | --- | --- |
| ANE vector drain | `0x8cca948`, `0x8ccb674` | drain `[x19..+8/+0x10]`, free each element (`ldr x1,[x22,#-8]!; str xzr,[x22]`), then free the backing buffer; `retab` (self is `x19`) |
| ANE array-of-objects dtor | `0x8c624b0`, `0x8c62a28` | free `[x19,#0x10]` (then `str xzr`), iterate `[x19,#0x1c0..0x1d0]` freeing elements, free `[x19,#0x1d8]` buffer |
| ANE array-of-objects dtor | `0x8c63d80`, `0x8c63ff4` | iterate `[x20,#0xa0]` calling element dtor `0x8c6300c` then freeing each; free `[x19,#8]` (`str xzr`), `x19+0xe8`, `x20`, `x19+0x88`, `x19+0x50`, then `x19` |
| ANE stack-temp / list | `0x8c9eba0`, `0x8c9ed38`, `0x8c9f660`, `0x8ca8688`, `0x8d38bdc`, `0x8d38c5c` | §5 dispositions (stack-held node, sub-object helper, list unlink) |
| AKS list drain | `0x95b79fc` | `[x19,#0x1a0]` is a **lock** (`bl 0x95f44fc`/`0x95f450c`); then linked-list unlink (`str x9,[x10]`/`str x9,[x23]`) |
| IOHID | `0xa0dbf3c`, `0xa0e76d0` | §5 dispositions (container passed to helper; list drain) |

The `str xzr,[slot]` writes confirmed in the ANE drains are exactly the
invalidate the dialectic requires; where the free is un-invalidated the storage
belongs to the dying container. No site leaves a live, subsequently-dereferenced
pointer in a **surviving, externally-reachable** object.

### Verdict (index-independent)
Condition 1 is **unmet** under both the alloc-indexed (§3/§5/§6) and the
free-indexed (this section) lens. 331 typed-free sites → 16 LIVE → 0 genuine.
Objective unchanged: `kread backend: NONE`, `kwrite backend: NONE`, uid 501.

