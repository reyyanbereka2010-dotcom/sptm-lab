# decmpfs 113910 leak pairing scorecard

> **Update 2026-11-05:** leak confirmed **unstable** (0/50+20 stable offsets)
> and confined to the produce-0 64 KiB slot. Lead closed as read-only sidecar —
> see `results/decmpfs_disposition_2026-11-05.md`.

**Claim class:** [O] on-disk read blobs; [I] pairing suggestions.

Write-pairing via decmpfs itself: **closed negative** (STATUS 105 — one new
under-production check in 27.2; stores bounded). This file scores whether
leaked bytes *help* aim a **separate** bug.

## chunked-count-mismatch (8 runs)
- distinct content hashes: 1
- no kernel-pointer-shaped qwords in any run

## chunked-produce0-all (8 runs)
- distinct content hashes: 1
- no kernel-pointer-shaped qwords in any run

## chunked-produce0-one (8 runs)
- distinct content hashes: 8
- pointer-shaped qwords (aggregate):
  - `0xffffffff04000020` (kernel-tagged) × 1
  - `0xffffef3304000020` (kernel-ish) × 1
  - `0xffffffbb04000020` (kernel-tagged) × 1
- **stability:** varies — ASLR / heap noise

## chunked-short-last (8 runs)
- distinct content hashes: 1
- no kernel-pointer-shaped qwords in any run

## chunked-valid (8 runs)
- distinct content hashes: 1
- no kernel-pointer-shaped qwords in any run

## chunked-zlib-corrupt (8 runs)
- distinct content hashes: 8
- pointer-shaped qwords (aggregate):
  - `0xfffffffffffffef3` (kernel-tagged) × 6
  - `0xfffffffffef3b050` (kernel-tagged) × 4
  - `0xfffffffffffef3b0` (kernel-tagged) × 3
  - `0xfffffef3b05041c8` (kernel-ish) × 2
  - `0xfffffffef3b05041` (kernel-tagged) × 1
  - `0xffffffffffffffff` (kernel-tagged) × 1
  - `0xffffffff00000001` (kernel-tagged) × 1

## groom (6 runs)
- distinct content hashes: 6
- pointer-shaped qwords (aggregate):
  - `0xffffffff00000000` (kernel-tagged) × 1

## groom_ports (20 runs)
- distinct content hashes: 20
- pointer-shaped qwords (aggregate):
  - `0xffffffffffffffff` (kernel-tagged) × 1
  - `0xffffffff00000001` (kernel-tagged) × 1
  - `0xffff63ffcfffb8e7` (kernel-ish) × 1
  - `0xffffffe1c10f2620` (kernel-tagged) × 1
  - `0xfffffc3840ea1428` (kernel-tagged) × 1

## inline-size-mismatch (8 runs)
- distinct content hashes: 1
- no kernel-pointer-shaped qwords in any run

## inline-valid (8 runs)
- distinct content hashes: 1
- no kernel-pointer-shaped qwords in any run

## Pairing targets (if leak stabilizes)

| Second bug | Needs from leak | Lab status |
|------------|-----------------|------------|
| QuickLook PDF shading (112611) | DSC slide + heap layout | userspace write in extension [O] |
| IMF / DCP race (112459) | kernel text slide | race not weaponized [D] |
| SPTM TOCTOU | PA / zone hint for PT pages | not observed in leak scans [I] |
| IOSurface UAF | object address | UAF repro’d; zones block write [O] |

**Bottom line [I]:** 113910 remains a **read** sidecar; kernel **write** still
requires another primitive or the SPTM DMA chain.
