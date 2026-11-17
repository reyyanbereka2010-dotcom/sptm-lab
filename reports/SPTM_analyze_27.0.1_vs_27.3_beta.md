# SPTM analyze delta: 27.0.1 24A446 vs 27.3 beta 24C5037i

| | 27.0.1 24A446 | 27.3 beta 24C5037i |
| size | 1196064 | 1212448 |
| sha256 | `92f1f932d0a5bc8b2c47c2b7764f319f9575a04ccb387cc70c3a4d28a2f196e8` | `caee8447264a644e31ea2e729dde3b1c74d19dc1ed547b29bfaa6b3d2ef2106e` |

## Mach-O segments

| segment | old vmsize | new vmsize |
|---------|----------|----------|
| `__BOOTDATA` | 98304 | 98304 |
| `__DATA` | 81920 | 81920 |
| `__DATA_CONST` | 32768 | 32768 |
| `__LAST` | 16384 | 16384 |
| `__LATE_CONST` | 475136 | 475136 |
| `__LINKEDIT` | 16384 | 16384 |
| `__TEXT` | 98304 | 98304 |
| `__TEXT_EXEC` | 393216 | 409600 ** |

## VIOLATION_* delta

- Only 27.0.1 24A446: (none)
- Only 27.3 beta 24C5037i: ['VIOLATION_NVME_ILLEGAL_HIBERNATION_QUEUE_LATCH', 'VIOLATION_T8110_DART_UNGANG_GAPF_RACE']

## SPTM_FUNCTIONID_* (first-seen order)

- 27.0.1 24A446: 40 ids
- 27.3 beta 24C5037i: 41 ids
- **New in 27.3 beta 24C5037i:** `['SPTM_FUNCTIONID_REMAP_REGION_RNX']`

## Keyword string deltas (symmetric difference)

### `remap` (4 asymmetric strings)
- [27.3 beta 24C5037i] `%s: dart %p (%s:%u): relaxed_rw_protections and allow_pte_remap are not supported together`
- [27.3 beta 24C5037i] `SPTM_FUNCTIONID_REMAP_REGION_RNX`
- [27.3 beta 24C5037i] `sptm_prepare_region_for_remapping`
- [27.3 beta 24C5037i] `sptm_remap_region_rnx`

### `papt` (3 asymmetric strings)
- [27.3 beta 24C5037i] `%s(%s:%d) - papt_start(%#llx), num_mappings(%u), flags(%#x)`
- [27.3 beta 24C5037i] `target_papt.num_mappings`
- [27.3 beta 24C5037i] `target_papt.start`

### `alias` (1 asymmetric strings)
- [27.3 beta 24C5037i] `%s: (range %s): no primary range found for requested alias at phys %p, size %u`

### `dekker` (4 asymmetric strings)
- [27.3 beta 24C5037i] `%s: UAT Dekker gate acquisition timed out after %llu ns (spun for %llu cycles)`
- [27.3 beta 24C5037i] `%s: UAT Dekker lock acquisition timed out after %llu ns (spun for %llu cycles)`
- [27.3 beta 24C5037i] `uat_dekker_gate_lock`
- [27.3 beta 24C5037i] `uat_dekkerlock_lock`

### `iommu_read` (2 asymmetric strings)
- [27.3 beta 24C5037i] `%s(%s:%d) - fte(%p), new_type(%s), page_flags(%u), read_refcnt(%d) iommu_read_refcnt(%u)`
- [27.3 beta 24C5037i] `%s: %s: iommu_read_refcnt (0x%hhx) > read_refcnt(0x%x) for FTE %p`

### `tlbi` (7 asymmetric strings)
- [27.3 beta 24C5037i] `%s: Failed to verify TLBI`
- [27.3 beta 24C5037i] `%s: The GMMU TLBI verification register should be 8B-aligned`
- [27.3 beta 24C5037i] `%s: gmmu-tlbi-verification-bit (%llu) is unset or out of range [0, 63]`
- [27.3 beta 24C5037i] `%s: verify-gmmu-tlbis-at-sync is enabled but gmmu-tlbi-verification-reg is not set`
- [27.3 beta 24C5037i] `gmmu-tlbi-verification-bit`
- [27.3 beta 24C5037i] `gmmu-tlbi-verification-reg`
- [27.3 beta 24C5037i] `verify-gmmu-tlbis-at-sync`

### `ungang` (3 asymmetric strings)
- [27.3 beta 24C5037i] `%s: dart %p (%s:%u): Inconsistent unganged clock protection configuration`
- [27.3 beta 24C5037i] `(&dart_gapf_ungang_map[state->gapf_ungang_map_index].lock)`
- [27.3 beta 24C5037i] `VIOLATION_T8110_DART_UNGANG_GAPF_RACE`

### `gapf` (2 asymmetric strings)
- [27.3 beta 24C5037i] `(&dart_gapf_ungang_map[state->gapf_ungang_map_index].lock)`
- [27.3 beta 24C5037i] `VIOLATION_T8110_DART_UNGANG_GAPF_RACE`

## Pinned VA windows

(skipped — image sizes differ)

- `sptm_remap_region_rnx` in NEW @ file `0x29d0`
- `sptm_prepare_region_for_remapping` in NEW @ file `0x2d63`
- `iommu_read_refcnt` in NEW @ file `0xf668`
