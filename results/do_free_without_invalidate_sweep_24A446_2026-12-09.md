# Free-without-invalidate sweep — app-reachable `KT_DATA_ONLY` types (iPhone17,5 / 24A446)


## 1. Method [O]

For each app-reachable `KT_DATA_ONLY` type's `kalloc_type_view` VA: find every
`adrp`+`add` reference image-wide, resolve the following call (`bl` → auth-stub →
per-kext pointer table → kernel wrapper), classify the wrapper (ALLOC vs FREE), and
for each FREE test whether the pointer's **source field is rewritten before the
call**. A free whose source field is left pointing at the freed object, in an
object that survives, is the primitive half.

Wrapper identities [O]: ALLOC = `view+0x28`-flags wrapper (`0xb2d0948`), FREE =
`kfree_type_impl` family (`0xb2d0b44` → `0xabe8414`).

## 2. Results [O]

| type (kext) | size | site | kind | free discipline |
| --- | --- | --- | --- | --- |
| `ANEReqCallbackData` (ANE) | `0x40` | `0x8d46a10` / `0x8d46fe0` / `0x8d64d28` | FREE | source `x19+0x41c8` **replaced** (new ptr stored) — clean |
| `sCSneCmdProcedureCallTriggerCacheRequest` (ANE) | `0x268` | `0x8d57a9c` | FREE | `x19+0x3160` rewritten — clean |
| `ANECircularBufferInfo` (ANE) | `0x7f8` | `0x8d468d4` / `0x8d4690c` / `0x8d46ff8` / `0x8d64d40` | FREE | `x19+0x120` zeroed (`stp xzr,xzr,[x19,#0x118]`) before free — clean |
| `SegmentInfo` (ANE) | `0x34` | `0x8c62950` | — | collection-remove loop; not a direct single-field free |
| `ANEStatsLogFileManager` (ANE) | `0x1` | `0x8c4b618` | FREE | `x19+0x140` rewritten — clean |
| `RtRuntimePlanarMapOperationDescriptionPrivate` (ANE) | `0x48` | `0x8ca2adc` / `0x8ca2b34` / `0x8ca2b8c` | FREE | `x0+0x98` not rewritten — **destructor context (§3)** |
| `toneMapLUT_t` (M2Scaler) | `0x2010` | `0x91295b4` | ALLOC | free via generic/var path — no view reload |
| `A119_in_args__`/`A120_out_args__`/`A122_in_args__` (DCP) | `0x106c`/`0x1004`/`0x106c` | `0x91ec660`/`0x91ec850`/`0x91eca98` | ALLOC | free via generic path |
| `IOHIDElementPrivateCalibrationData` (IOHID) | `0x1c` | `0xa0fe1c0` | ALLOC | free via generic path |
| `IOSurfaceColorAndSpatialKeysStruct` (IOSurface) | `0x84` | `0xa358598` | FREE | `x19+0x260` rewritten — clean |
| `IOSurfaceDescriptorPrivate` (IOSurface) | `0x150` | `0xa3674a0` | ALLOC | free via generic path |
| `RequestHandling` (JPEG) | `0x4` | — | **NO REFERENCE** | dead/unreachable code |

## 3. The one non-trivial site — destructor, not a live reuse [O]

`RtRuntimePlanarMapOperationDescriptionPrivate` free sites are inside the
**destructors** of its owner `RtRuntimePlanarMapOperationDescription`
(`site.RtRuntimePlanarMapOperationDescription`, view `0x7ffc230`, size `0xa0`,
flags `0x64` — pointer-bearing). The pre-free prologue is a destructor tell:

```
adrp x16,#0x7fec000; add x16,#0xa20; add x16,#0x10   ; class vtable
mov  x17,x0; movk x17,#0x4e5,lsl#48
pacda x16,x17
str  x16,[x0]            ; install vtable (destructor)
ldr  x1,[x0,#0x98]       ; owned RtRuntimePlanarMapOperationDescriptionPrivate*
cbz  x1, skip
bl   kfree_type(view 0x7ffc1f0, x1)
```
Three variants exist: two free `+0x98` and return the object; the third (`0x8ca2b54`)
also frees the object (`kfree_type(view 0x7ffc230, x0)`). None calls another, so one
destruction frees `+0x98` exactly once. `+0x98` is not zeroed because the object is
being destroyed — expected in C++, not a live reuse. **Not a primitive.**

## 4. Verdict [O]

Across all 13 remaining app-reachable `KT_DATA_ONLY` types (20 reference sites):
every free either rewrites its source field first (invalidate/replace), is a C++
destructor freeing an owned member in destruction context, or has no free site
(free via the generic/var data path, no view reload). **No site leaves a live,
subsequently-dereferenced pointer in a surviving typed object.** Condition 1 is
**unmet** for the full app-reachable data-only set. Objective verdict unchanged:
`kread backend: NONE`, `kwrite backend: NONE`, uid 501.

