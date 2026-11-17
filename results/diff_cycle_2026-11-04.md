# Diff → RE → device cycle log (2026-11-04)

Device: MiPhone iPhone14,6 **24A446** (vuln baseline). **Non-destructive only** (no double-close iosclirace, no panic-hunt iosrace, no heavy race pressure).

## Big patches (27.0.1 → 27.2 → 27.3 beta) [O offline]

### SPTM (firmware)
- **27.0.1→27.2:** TOCTOU legs (iommu refcnt, TLBI verify strings, Dekker, UNGANG_GAPF_RACE, drain/unmap).
- **27.2→27.3 beta:** **REMAP_REGION_RNX** + prepare/remap API; ~270 KiB `__TEXT_EXEC` churn; retype/refcnt **recompiled** at same VAs.
- **24A446 lacks all of the above** — device campaigns stay on retype TOCTOU class.

### Kernel kexts (24A446 vs 24B119 patch_hunt — raw func count)
Top churn (many may be VA-move noise): M2ScalerCSC, kernel, H11ANE, AVE2, apfs, PMGR, NVMe, RTBuddy.
**Use semdiff** for real semantic changes (IOSurface: 944 raw → ~9 semantic per tool doc).

### Security-named deltas (prior reports)
- **IOSurface** 27.2 not-ready / helper-list [112477 class]
- **IOMobileFramebuffer** IMF [112459]
- **AppleFSCompressionTypeZlib** decmpfs [113910] — under-production check in 27.2
- **AppleM2ScalerCSCDriver** massive func count delta — verify semantically

## Cycle steps (this session)
1. semdiff top kexts 24A446→24B119
2. REA: SPTM 27.3 remap strings / dispatch
3. Device: iosclirace (IOSurface), decmpfs groom, imf/imfrace, fuzz patched surfaces
