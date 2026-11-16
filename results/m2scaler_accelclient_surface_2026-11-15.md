# Next path to kern rw — the M2Scaler accelerator selector surface the census never saw (2026-11-15)

**Ask:** "next path that closest to kern rw".
**Standing gate (unchanged):** `target proof: CLOSED`, `kread backend: NONE`,
`kwrite backend: NONE`, uid 501. No device claim in this pass (both `MiPhone`
and `Ab. B` show `unavailable` in `devicectl list devices`; this is host-only).

**One-line result.** The app-reachable `IOSurfaceAcceleratorClient` selector
space (**12 selectors**) is **absent from every app-openable census** because its
dispatch table is **stride `0x30`** and the census only knows `0x18`/`0x28`. Its
handlers (`user_transform_surface`, `user_kernel_tests`, …) and their callees are
therefore the largest genuinely-unaudited app-reachable kernel surface in the
tree, and they are the closest thing to a new write primitive found this pass.

Images: A = `lab/kc/kernel-24A446.decompressed` (27.0.1, base
`0xfffffff007004000`); KDK/aarch64 symbol map =
`kernel-24A446.decompressed.symbols.plus.json` (42,123 names) +
`kernel-24A446.vtable_methods.json`.

---

## 1. The blind spot is a stride, not a caller — [O]

`results/kctriage_0x18_2026-11-15/kctriage_all_24A446_0x18_validated.json`
enumerates **68 kexts with dispatch tables**. `com.apple.driver.AppleM2ScalerCSCDriver`
is **not one of them** (zero table rows). The census scanner (`lab/kc/kctriage.py`,
`lab/kc/method_table.py`) decodes exactly two layouts — classic
`IOExternalMethodDispatch` (24 B) and the 2022 variant (40 B).

The M2Scaler accelerator client does not use either. Its selector map is
returned by the C++ method `IOSurfaceAcceleratorClient::getTargetAndMethodForIndex`
at `0xfffffff008d01ffc`:

```
0x8d01ffc  bti     c
0x8d02000  cmp     w2, #0xb
0x8d02004  b.hi    0x8d02034          ; index > 11 -> return NULL
0x8d02008  mov     w8, #0x30          ; <-- entry stride 0x30 (48 B)
0x8d0200c  adrp    x9, 0x7e42000
0x8d02010  add     x9, x9, #0xe70     ; table base 0xfffffff007e42e70
0x8d02014  umull   x8, w2, w8
0x8d02018  str     x0, [x1]
0x8d0201c  cmp     x8, w8, sxtw
0x8d02020  add     x0, x9, w8, sxtw    ; entry = base + index*0x30
0x8d0202c  csel    x0, x0, x16, eq
0x8d02030  ret
0x8d02034  mov     x0, #0
0x8d02038  ret
```

A 48-byte entry stride is not one of the two layouts the census understands, and
the table carries no in-image pointer that would pull it into any other pass.
The kext is therefore invisible to the "app-openable surface is clean" negative
that §1 of `results/kctriage_0x18_reaudit_2026-11-15.md` re-validated.

The heuristic enumerator `lab/kc/dispatch_any_stride.py` *can* be asked for
`0x30`, but it only produces unranked candidates and it was never re-run over the
openable set after the 0x18 fix; the authoritative layout is the method above.

---

## 2. The surface — 12 app-reachable selectors — [O]

Decoding `0xfffffff007e42e70` at stride `0x30` (12 entries; the handler pointer
sits at entry `+0x8`):

| idx | handler | entry `+0x18` | entry `+0x20` | entry `+0x28` |
|---:|---|---:|---:|---:|
| 0 | `IOSurfaceAcceleratorClient::user_capture_surface(CaptureSurfaceArgs*, …)` | 3 | — | `0xffffffff` |
| 1 | `…::user_transform_surface(TransformSurfaceData*, …)` | 3 | `0x1b0` (432) | 0 |
| 2 | `…::user_abort_copies()` | 0 | 0 | 0 |
| 3 | `…::user_abort_captures()` | 0 | 0 | 0 |
| 4 | `…::user_set_filter(SetFilterArgs*, …)` | 3 | `0x20` (32) | 0 |
| 5 | `…::user_get_iosurfaceaccelerator_id(uint*)` | 0 | 0 | 1 |
| 6 | `…::user_kernel_tests(IOSAKernelTestsArguments*, …)` | 3 | `0xfa8` (4008) | 0 |
| 7 | `…::user_get_histogram(void*, …)` | 3 | 8 | 0 |
| 8 | `…::user_get_iosaDiag(void*, …)` | 3 | 8 | 0 |
| 9 | `…::user_get_estimation(TransformEstimationData*, …)` | 3 | `0x10` (16) | 0 |
| 10 | `…::user_set_client_property(IOSurfaceAcceleratorClientProperty*, …)` | 3 | `0x18` (24) | 0 |
| 11 | `…::user_get_capabilities(void*, unsigned long*)` | 2 | 0 | `0xffffffff` |

Column meaning is read from the four numeric fields the entry carries (struct/
scalar in/out sizes and count selectors); the exact role of the two `3`/`2`/`0`
markers is not re-derived here — only the handler identity and the declared
sizes are used below. What matters for reachability: these are the *only*
externally callable methods of the accelerator client, and every one of them is
absent from the census JSON.

Two handlers stand out on declared-size alone: **`user_kernel_tests`** declares a
**4008-byte structure output**, and it is literally the "kernel tests" entry
point. **`user_transform_surface`** carries the 432-byte
`TransformSurfaceData*` on the main transform path.

Reachability substrate (carried from prior device passes, not re-run here):
`results/wsB_memmap_inventory.md` §1/§1.4 records that `IOSurfaceAcceleratorClient`
(for `AppleM2ScalerCSCDriver`) **"service opens"** from an app container;
`results/scaler_spu_small_recheck_2026-11-09.md` records the scaler as "a
reachable but bounded `IOSurfaceAccelerator` client". `clientMemoryForType` is a
dead `kIOReturnError` stub, but that is one method, not the 12-selector map.

---

## 3. The `+0x140` question is now closed — the site is `enqueueFrame` — [O]

This pass also settled the last **inferred** item of §8.3/§9.5 of
`results/m2scaler_0x8d5bc2c_planeclamp_2026-11-15.md` (the receiver class of the
in-kext `add x8,x16,#0x140; … blraa` sites was argued from a *macOS* comparison).

`AppleM2ScalerCSCHalMSR23::configureStart_gatedContext` resolves its
`safeMetaCast` argument to `[0xfffffff007e3f258]` = `IosaFirmwareControlMSR23::gMetaClass`,
and the object's vtable slot `+0x140` is:

| slot | target | symbol |
|---|---|---|
| `+0x140` | `0xfffffff008ce5528` | `IosaFirmwareControlMSR23::enqueueFrame(M2ScalerCSCRequest*)` |
| `+0x148` | `0xfffffff008ce5614` | `IosaFirmwareControlMSR23::canEnqueueFrame(M2ScalerCSCRequest*)` |

So the `+0x140` site dispatches the firmware **enqueue**, not `setTransformFormat`.
The base-class check corroborates it: `vtable for AppleM2ScalerCSCHal` slot
`+0x140` = `0x8d2b3f0` and `vtable for AppleM2ScalerCSCHalMSR` slot `+0x140` =
`0x8d5bc2c` (`setTransformFormat`) — the slot **index is identical** in base and
derived classes, so a base-typed dispatch would also be `+0x140` and would have
appeared in the §9.4 whole-image census, which it did not. Combined with the
`0` direct `bl`/`b` callers (§9.3), **`setTransformFormat` has no statically
visible caller** on 24A446.

**Consequence for `T-M2S-PLANES`:** the 27.3 plane clamp is, on the evidence
available, a **defensive** fix — the method it protects is not reached by any
site this image contains. `T-M2S-PLANES` therefore keeps its meaning but its
expected outcome moves toward the *fail* branch (surface rejected or method never
sees it). This is a negative result about the strongest confirmed bound defect,
recorded so it is not re-litigated as if the delivery gate were still open.

---

## 4. Where the write would have to live — [O]

AM2S `__text` contains **1,023 `str/strb/strh/stur` with a register-indexed
address** (`[xBase, xIndex(, lsl #n)]`). None of them has ever been fed through
the openable audit, because the kext has no census table. The
`M2ScalerCSCRequest`-parameterised virtual path
(`enqueueFrame`/`canEnqueueFrame`/`generateTileDescriptor`/`fixupApGeneratedTileDesc`/
`fixupTileDescNcBuffer`/`processSdTileInfo`/`processSdTimingInfo`/…) is the
natural sink set: it is exactly the "user-parameterised request written into
fixed descriptor arrays" shape that the 27.3 `setTransformFormat` clamp belongs
to, minus the delivery problem — these *are* reached from `configureStart`.

Spot-checked this pass: `processSdTimingInfo` (`0x8ce607c`) has three
register-indexed stores (`str x14,[x13,x8,lsl#3]` …) — all inside loops with a
**constant counter `#5`** into a 40-byte stack array. **Bounded.** It is one of
1,023; the remaining ones are the audit.

---

## 5. Ranked next paths (closest to kern rw first)

1. **`T-ACCEL-TABLE` — audit the 12 accelerator selectors (host, decisive now).**
   For each handler in §2, follow the direct + virtual callees and look for a
   store whose **index or length derives from `structureInput`** without a
   dominating bound. Pass = ≥1 such store → a new app-reachable write-shaped
   candidate (feeds G1 with a *reachable* surface, unlike `T-M2S-PLANES`).
   Fail = every store is capacity-checked/count-bounded, matching the census's
   `0x18` result and closing the surface with names.
2. **`T-CENSUS-SELMAP` — fix the census to enumerate `getTargetAndMethodForIndex`
   selector maps of any stride, not just `0x18`/`0x28` tables (host).**
   The accelerator client proves at least one kext is invisible; the general
   question is how many others are. Cheap, and it makes the "openable surface is
   clean" negative true *for the selector-map layout too*, which it currently
   is not.
3. **`T-M2S-PLANES` (device, downgraded).** Keep the pass/fail definition, but
   §3 lowers its prior: the clamp looks defensive.
4. **`T-GUARD-27.3` — triage the 27.3 fix-shaped guards in app-reachable kexts
   (host).** The method that found M2Scaler's clamp and the AGX off-by-one.
   Ranked below `T-ACCEL-TABLE` only because the accelerator surface is a
   *reachability* gap, not a candidate-ranking gap.

The single host step that moves furthest: **`T-ACCEL-TABLE` on
`user_transform_surface` and `user_kernel_tests` first** (highest declared sizes),
then `T-CENSUS-SELMAP`.

**Decisive test named:** `T-ACCEL-TABLE` — "in the 12 `IOSurfaceAcceleratorClient`
selectors' callee closure, is there a store indexed/lengthed by
`structureInput` without a dominating bound?" Yes → OPEN candidate; No → the
surface closes negative.

---

## 6. Status

* **OPEN (new):** accelerator selector surface (`IOSurfaceAcceleratorClient`,
  12 selectors, stride `0x30`) — unaudited; `T-ACCEL-TABLE` decisive.
* **CLOSED [O, static]:** the `configureStart_gatedContext` `+0x140` receiver is
  `IosaFirmwareControlMSR23` (`enqueueFrame`); `setTransformFormat` has no static
  caller; `T-M2S-PLANES`'s expected outcome moves to *fail*.
* Standing verdict unchanged: `target proof: CLOSED`, kread `NONE`,
  kwrite `NONE`, uid 501.
