# decmpfs 113910 — disposition (2026-11-05)

**Claim classes:** [O] measured on device / host, [I] inference, [D] design.

This closes the decmpfs lead as an **unstable, read-only sidecar**. It does not
produce a KASLR leak and cannot produce a kernel write. Both were required for
it to feed uid 0, and neither is available.

---

## 1. What the bug is (host RE, [O])

- Keystore: `com.apple.AppleFSCompression.AppleFSCompressionTypeZlib`
  (in `lab/kc/kernel-24A446.decompressed`). 576 insns `__text`.
- 24A446 → 24B119 (`lab/decmpfs_kext/diff_kext.py`) shows register-renumber
  noise only; the semantic change is the added new string in 27.2:
  `chunk %u produced %lld of %lld expected bytes` → an **under-production
  check** around the per-chunk inflate result. 24A446 lacks it.
- Trigger (`chunked-produce0-one`, `lab/decmpfs_gen.py`): type-4 chunked
  decmpfs whose chunk 0 is a valid zlib stream that inflates to **0 bytes**.
  The kernel accepts the short output, leaves the whole 64 KiB chunk slot
  unwritten, and the file read returns that slot's prior contents.
- **Read-only.** No store past a declared size; the fix is a check, not a bound.
  Consistent with `results/kern_write_places_2026-11-05.md` ("No (read)") and
  `results/kwrite_hunt_2026-11-04.md` ("27.2 checks block write pairing").

## 2. What the read-back actually is (device, [O])

50 runs of `decmpfs repeat 50 chunked-produce0-one` + 20 runs of
`decmpfs groom-ports 20` (`results/decmpfs_pull_2026-11-05/`, 70 bins):

- **All 50 runs:** bytes `[0x00000, 0x10000)` (chunk-0 slot) = nonzero residue;
  bytes `[0x10000, 0x20000)` (valid chunk-1 slot) = **entirely zero**.
  The leak is confined to the produce-0 chunk slot; the valid chunk never lands.
- **Shaping works [O]:** `groom-ports` (mach messages with OOL port descriptors)
  pushes 2048–4096 `pattern_hits` of the sprayed fill bytes (0x40/0x42/0x43)
  into the leaked slot. Attacker-controlled data reaches the disclosed region.

## 3. Stability — negative (device, [O])

`lab/decmpfs_pull_score.py` → `results/decmpfs_stability_2026-11-05.md`:

- **0 offsets** hold the same nonzero qword in ≥6 of 50 runs (both vectors).
- Frequent kernel-shaped qwords are **mask/float residue**, not pointers:
  `0xfffffffe00000000` ×43, `0xffffffff00000000` ×13 — these are what make the
  classifier report "kernel" counts; they carry no address.
- Genuine pointer runs appear **once each at moving offsets**:
  - `chunked-produce0-one_r40`: a coherent **monotonic run of 99 kernel
    pointers** at `+0x0d220 … +0x0d530` (`0xffffffff5e03fea0` →
    `0xffffffffffa80df0`, deltas ~12–19 MB). 105 kernel qwords total.
  - `r36` 43, `r42` 73, `r44` 48 (mostly `0xffffffffffffffff` / stride
    `0xfffffffe00000000`), `r19` 30 (incl. `0xffffff84af36…`), `r3` 5.
  - The r40 array is the only structured one; its huge/varied deltas match no
    fixed-size kernel object array, and it reappears at no fixed offset.

**Verdict:** the leak is **uninitialized-buffer residue**, not a channel to a
specific kernel object. It cannot be turned into a stable pointer leak by the
grooming already tried.

## 4. Why this cannot reach uid 0

1. **No write.** decmpfs is read-only on 24A446 and 27.2 hardens it. ucred
   patching needs a write; decmpfs supplies none.
2. **No stable aim.** Even as a KASLR/heap oracle it fails: 0 stable offsets,
   pointer-shaped content varies run-to-run and offset-to-offset. The r40
   monotonic array is a 1-in-50 residue draw, not a reproducible read.

To make (2) useful one would need to (a) deterministically occupy the released
64 KiB slot with a known pointer-bearing object, and (b) keep it stable across
allocations. Neither (a) nor (b) has been achieved; the slot's provenance is a
generic freed page, and the allocator does not honor attacker ordering at that
granularity from uid 501.

## 5. Artifacts

- `results/decmpfs_pull_2026-11-05/` — 70 bins; `chunked-produce0-one_r40.bin`
  is the lone structured leak.
- `results/decmpfs_stability_2026-11-05.md` — per-offset stability (n=50/20).
- `lab/decmpfs_pull_score.py` — pull + score driver.
- `JBApp/DecmpfsSweep.swift` — `repeatSweep` / `groomSweep` /
  `groomPortsSweep` (device side).
- `lab/decmpfs_gen.py`, `lab/decmpfs_sweep.py`, `results/decmpfs_vectors/` —
  vector format + generator.
- `lab/decmpfs_kext/diff_kext.py` — 24A446↔24B119 kext diff.
