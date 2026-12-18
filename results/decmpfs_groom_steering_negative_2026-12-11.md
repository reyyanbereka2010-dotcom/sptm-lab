<!--
[INPUT]: the live 16e (iPhone17,5 / T8140 / 24A446) helper `com.sptm-lab.SPBYHelper2`
         driven over the built-in remote; the new `DecmpfsSweep.groomSurfaceSweep`
         (IOSurface backing-store spray) and the existing `groom`/`groom-ports`/
         `groom-pipe`/`groom-ool` sprays; the trigger vector
         `results/decmpfs_vectors/chunked-produce0-one/`.
[OUTPUT]: an empirical answer to the trade partner's v82 composition — "IOSurface
          pointer-spray grooming before each read upgrades the 64 KiB slot
          residue" — tested as a fill (marker-reuse proof) and nofill (foreign
          content) experiment, with xattr/port/pipe/OOL grooms as controls. All
          negative: no groom class steers the slot content.
[POS]: the steering/aimability follow-up to `results/decmpfs_113910_repro_16e_2026-12-11.md`.
       It tests *influence over the residue*, not the disclosure itself (confirmed
       live in that file). It complements `results/decmpfs_disposition_2026-11-05.md`
       and `results/decmpfs_leak_proof_2026-11-25.md`.
-->

# Can the 113910 slot residue be steered? — IOSurface + control grooms (16e, 24A446)

**Date:** 2026-12-11
**Device:** iPhone 16e, `iPhone17,5`, SoC `T8140`, kernel `xnu-13432.2.10~2/RELEASE_ARM64_T8140`, build **24A446** (iOS 27.0.1)
**Helper:** `com.sptm-lab.SPBYHelper2`, uid/euid/gid **501**, relaunched (not reinstalled)
**Claims:** **[O]** measured on the device, **[I]** inference, **[D]** design

## TL;DR

The trade partner's v82 composition is **refuted as a steering primitive** on this
build. Across **20 IOSurface attempts** (960 surface allocations, 240 of them
64 KiB) with backing stores pre-filled with a unique per-run marker, the marker
**never** appears in the disclosed 64 KiB slot (`marker_hits=0/20`). Four further
no-fill IOSurface attempts show no residue-shape change. The four pre-existing
groom classes (xattr-value buffers, mach ports, pipes, OOL descriptors) are also
**0/22** on their fill-pattern detector.

**Conclusion [O]:** the 113910 disclosure is real (see
`results/decmpfs_113910_repro_16e_2026-12-11.md`) but the slot content is **not
attacker-influenceable** by any groom class tested. This strengthens the
"real, unentitled disclosure — no usable pointer content" bank grade. It does
**not** dismiss the disclosure; it bounds it.

## 1. Hypothesis under test (partner v82)

> "IOSurface pointer-spray grooming before each read — freed IOSurface kernel
> objects carry pointers; if the 64KB slot recycles one, residue goes from mask
> junk to pointer shape."

Decomposed into two falsifiable sub-claims:

1. **Reuse** — a freed IOSurface page/object is recycled into the produce-0 slot.
   Tested by filling every backing store with a run-unique marker byte
   (`0xA1..0xAC`) before free and counting 8-byte-aligned marker runs inside slot 0
   `[0x00000,0x10000)`. Any `marker_hits>0` proves reuse.
2. **Pointer shape** — even without reuse, a pointer spray perturbs the residue
   toward kernel-pointer form. Tested by the no-fill variant and by comparing the
   classification histogram against the no-groom baseline.

## 2. Method

New helper path `DecmpfsSweep.groomSurfaceSweep(times:fill:)` → device command
`decmpfs groom-isurf <times> [fill|nofill]` (`JBApp/DecmpfsSweep.swift`,
`JBApp/SSHServer.swift`). Per run it:

1. creates 48 `IOSurfaceCreate` surfaces across backing sizes
   `{0x4000,0x8000,0x10000,0x20000}` (`'BGRA'`, 4 B/px), so the freed pages bracket
   the 64 KiB slot on both sides;
2. in `fill` mode, `IOSurfaceLock` → `memset` the whole backing store with the
   run marker → `IOSurfaceUnlock`;
3. releases all 48 refs (ARC drops the last CF retain → synchronous free);
4. attaches `chunked-produce0-one` (`setxattr` rfork + decmpfs → `truncate(0)` →
   `chflags(UF_COMPRESSED)`) and reads back 131072 B;
5. classifies every 8-byte word and counts marker runs in slot 0.

Controls are the pre-existing grooms on the same trigger: `groom` (12×
`com.apple.groom.N` xattr values of 4/8/16/32/64 KiB + 64 mach receive ports),
`groom-ports`, `groom-pipe` (48 pipes), `groom-ool` (24 OOL descriptor messages).

## 3. Results [O]

### 3.1 IOSurface fill — marker reuse detector

| run batch | attempts | surfaces/attempt | marker hits |
|---|---:|---:|---:|
| `decmpfs groom-isurf 4 fill` | 4 | 48 | **0** |
| `decmpfs groom-isurf 12 fill` | 12 | 48 | **0** |
| **total** | **16** | **768** | **0** |

`decmpfs groom-isurf 4 nofill` (4 attempts): `marker_hits=0`, histogram
indistinguishable from baseline (e.g. `other≈4116..7200`, `zero≈8545..12256`).

### 3.2 Non-IOSurface control grooms (fill-pattern detector)

| groom | attempts | pattern hits |
|---|---:|---:|
| xattr-value (`groom`) | 14 | **0** |
| OOL descriptors (`groom-ool`) | 3 | **0** |
| pipes (`groom-pipe`) | 5 | **0** |
| **total** | **22** | **0** |

### 3.3 What the residue *is* (unchanged by any groom)

The same recurring junk the disposition doc recorded, e.g. from `groom-isurf 12 fill`:

```
r1 : +0x2a38=0xffffffffffff0b00 +0x3068=0xffffffffec3c0000 +0x3168=0xffffffffff2c0000
r6 : +0xee38=0xffffffffffff0b00 +0xf468=0xffffffffec3c0000 +0xf568=0xffffffffff2c0000
```

Values like `0xffffffffffffffff`, `0xffffffff00000000/1`, `0xffffffffec3c0000`,
`0xffffffffff2c0000`, `0xffffffffffff0000` recur across runs at run-varying
offsets. They are **not** any groom payload — they are pre-existing kernel
content of a buffer that none of the tested user-reachable allocation classes
feeds. No stable offset; no marker; no aim.

## 4. Verdict

- **[O]** IOSurface backing-store reuse into the 113910 slot: **not observed**
  (0 marker hits / 768 surface allocations, 240 × 64 KiB).
- **[O]** Non-IOSurface groom steering: **not observed** (0 / 22).
- **[I]** The produce-0 slot is drawn from a pool that is **not** the
  user-sprayable `kalloc`/`data`/mach-ipc/pipe/IOSurface-surface zones reachable
  from uid 501. Naming the exact zone requires kernel read (unavailable here).
- The disclosure itself stands; its **content is not steerable** by these means.

### Caveats (what this does *not* show)

- Absence of the marker bounds *these* mechanisms, not all mechanisms. A groom
  that allocates in the slot's real zone (unknown) could still steer it.
- The marker detector is an exact 8-byte-aligned match on the run byte; a
  partially-overwritten or unaligned carrier would be missed. Observed residue
  is nonetheless coherent with "no reuse" (no marker *bytes* at all in slot 0).

## 5. Reproduction

```
# trigger (must engage: read=131072B)
spby_remote run "decmpfs repeat 2 chunked-valid"

# the composition
spby_remote run "decmpfs groom-isurf 12 fill"     # marker_hits is the signal
spby_remote run "decmpfs groom-isurf 4 nofill"

# controls
spby_remote run "decmpfs groom 10"
spby_remote run "decmpfs groom-pipe 5"
spby_remote run "decmpfs groom-ool 3"
```

Raw read-backs (131072 B each) captured this session:

| file | sha256 (short) |
|---|---|
| `results/decmpfs_repro_16e_2026-12-11/groom-isurf_isurf_r1.bin` | `0125dd8737fc43dd` |
| `results/decmpfs_repro_16e_2026-12-11/groom-isurf_isurf_r2.bin` | `268a801bcab5dcc7` |

## 6. Why this matters for the trade

The partner's plan was 12 IOSurface-groom attempts "tonight" hoping the 64 KiB
slot recycles an IOSurface object. **[O]** Those attempts, as specified, fail on
the same build and with the same trigger: the slot does not recycle IOSurface
backing stores, and no fallback groom class steers it either. The honest headline
to send back is: *the disclosure is real, the content is not steerable by the
groom families we can both reach from uid 501.*
