# SPTM remap-surface scope check — 2026-11-09

The `REMAP_REGION_RNX` lead is not present in the MiPhone target image. The
repository's SPTM diff records these strings as additions in 27.3 only:

```text
SPTM_FUNCTIONID_REMAP_REGION_RNX
sptm_prepare_region_for_remapping
sptm_remap_region_rnx
```

The 27.0.1 → 27.2 delta instead contains the later TLBI/GAPF verification
strings (`verify-gmmu-tlbis-at-sync` and
`VIOLATION_T8110_DART_UNGANG_GAPF_RACE`). The 27.3 remap API therefore cannot
be used as a device-side entry point on iOS 27.0.1 / 24A446.

This closes the apparent new SPTM slot-40 lead for MiPhone. It does not change
the earlier result that the 24A446 SPTM TOCTOU campaign produced zero
structured PTE observations and no kernel R/W or UID-0 transition.
