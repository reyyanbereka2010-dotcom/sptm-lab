# SPTM diff: 27.0.1 24A446 vs 27.3 beta 24C5037i

## Images
| | 27.0.1 24A446 | 27.3 beta 24C5037i |
|---|---|---|
| path | `sptm_27.0.1.bin` | `results/sptm_firmware_extract/27.3_24C5037i/sptm_24C5037i.bin` |
| size | 1196064 | 1212448 |
| sha256 | `92f1f932d0a5bc8b2c47c2b7764f319f9575a04ccb387cc70c3a4d28a2f196e8` | `caee8447264a644e31ea2e729dde3b1c74d19dc1ed547b29bfaa6b3d2ef2106e` |
| byte-identical | no | |

| build string | `SPTM-820.0.22|2026-08-08:13:24:32.076410|` | `SPTM-820.60.12|2026-10-24:01:08:56.464194|` |

## VIOLATION_* (string delta)

- **Only 27.0.1 24A446:** (none)
- **Only 27.3 beta 24C5037i:** ['VIOLATION_NVME_ILLEGAL_HIBERNATION_QUEUE_LATCH', 'VIOLATION_T8110_DART_UNGANG_GAPF_RACE']

## RACE_* (string delta)

- **Only 27.0.1 24A446:** (none)
- **Only 27.3 beta 24C5037i:** (none)

## SPTM_FUNCTIONID_* (string delta)

- **Only 27.0.1 24A446:** (none)
- **Only 27.3 beta 24C5037i:** ['SPTM_FUNCTIONID_REMAP_REGION_RNX']

## Security-relevant string deltas

### `dekker`
- [27.3 beta 24C5037i] `%s: UAT Dekker gate acquisition timed out after %llu ns (spun for %llu cycles)`
- [27.3 beta 24C5037i] `%s: UAT Dekker lock acquisition timed out after %llu ns (spun for %llu cycles)`
- [27.3 beta 24C5037i] `uat_dekker_gate_lock`
- [27.3 beta 24C5037i] `uat_dekkerlock_lock`

### `iommu_read`
- [27.3 beta 24C5037i] `%s(%s:%d) - fte(%p), new_type(%s), page_flags(%u), read_refcnt(%d) iommu_read_refcnt(%u)`
- [27.3 beta 24C5037i] `%s: %s: iommu_read_refcnt (0x%hhx) > read_refcnt(0x%x) for FTE %p`

### `UNGANG`
- [27.3 beta 24C5037i] `%s: dart %p (%s:%u): Inconsistent unganged clock protection configuration`
- [27.3 beta 24C5037i] `(&dart_gapf_ungang_map[state->gapf_ungang_map_index].lock)`
- [27.3 beta 24C5037i] `VIOLATION_T8110_DART_UNGANG_GAPF_RACE`

### `GAPF`
- [27.3 beta 24C5037i] `(&dart_gapf_ungang_map[state->gapf_ungang_map_index].lock)`
- [27.3 beta 24C5037i] `VIOLATION_T8110_DART_UNGANG_GAPF_RACE`

### `verify-gmmu`
- [27.3 beta 24C5037i] `%s: verify-gmmu-tlbis-at-sync is enabled but gmmu-tlbi-verification-reg is not set`
- [27.3 beta 24C5037i] `verify-gmmu-tlbis-at-sync`

### `tlbi`
- [27.3 beta 24C5037i] `%s: Failed to verify TLBI`
- [27.3 beta 24C5037i] `%s: The GMMU TLBI verification register should be 8B-aligned`
- [27.3 beta 24C5037i] `%s: gmmu-tlbi-verification-bit (%llu) is unset or out of range [0, 63]`
- [27.3 beta 24C5037i] `%s: verify-gmmu-tlbis-at-sync is enabled but gmmu-tlbi-verification-reg is not set`
- [27.3 beta 24C5037i] `gmmu-tlbi-verification-bit`
- [27.3 beta 24C5037i] `gmmu-tlbi-verification-reg`
- [27.3 beta 24C5037i] `verify-gmmu-tlbis-at-sync`

### `hibernation`
- [27.3 beta 24C5037i] `VIOLATION_NVME_ILLEGAL_HIBERNATION_QUEUE_LATCH`

### `clock protection`
- [27.3 beta 24C5037i] `%s: dart %p (%s:%u): Inconsistent unganged clock protection configuration`

### `ungang`
- [27.3 beta 24C5037i] `%s: dart %p (%s:%u): Inconsistent unganged clock protection configuration`
- [27.3 beta 24C5037i] `(&dart_gapf_ungang_map[state->gapf_ungang_map_index].lock)`
- [27.3 beta 24C5037i] `VIOLATION_T8110_DART_UNGANG_GAPF_RACE`

### `allow_pte`
- [27.3 beta 24C5037i] `%s: dart %p (%s:%u): relaxed_rw_protections and allow_pte_remap are not supported together`

### `relaxed_rw`
- [27.3 beta 24C5037i] `%s: dart %p (%s:%u): relaxed_rw_protections and allow_pte_remap are not supported together`

### `remap_region`
- [27.3 beta 24C5037i] `SPTM_FUNCTIONID_REMAP_REGION_RNX`
- [27.3 beta 24C5037i] `sptm_remap_region_rnx`

### `prepare_region`
- [27.3 beta 24C5037i] `sptm_prepare_region_for_remapping`

### `papt`
- [27.3 beta 24C5037i] `%s(%s:%d) - papt_start(%#llx), num_mappings(%u), flags(%#x)`
- [27.3 beta 24C5037i] `target_papt.num_mappings`
- [27.3 beta 24C5037i] `target_papt.start`

## Other notable strings (first 30 per side)

**27.0.1 24A446 only:**
- `!@6h`
- `#p9H`
- `%s(%s:%d) - fte(%p), new_type(%s), page_flags(%u), read_refcnt(%d)`
- `%s: dart %p (%s:%u): SID %u leaf page table flags present in level %hhu page table entry %#zx: 0x%016llx`
- `( 87@`
- `('87@`
- `(M@8( `
- `(k!%`
- `(ka-`
- `(kae`
- `)Qiy`
- `*`{t`
- `0x4B1D000000000002ULL`
- `4IOC`
- `4j6@`
- `6hBp9H`
- `9kA2`
- `;A9c`
- `=u>B`
- `@9),`
- `@9H1`
- `@9h-`
- `@9i/`
- `@y*-`
- `@y?!*kc`
- `@yJ,`
- `D@9h`

**27.3 beta 24C5037i only:**
- ` 87@`
- `!79T`
- `"@9q `
- `%79)!`
- `%s(%s:%d) - fte(%p), new_type(%s), page_flags(%u), read_refcnt(%d) iommu_read_refcnt(%u)`
- `%s(%s:%d) - papt_start(%#llx), num_mappings(%u), flags(%#x)`
- `%s: %s: iommu_read_refcnt (0x%hhx) > read_refcnt(0x%x) for FTE %p`
- `%s: (range %s): no primary range found for requested alias at phys %p, size %u`
- `%s: (range %s): reserved VA range must not have a physical address`
- `%s: Failed to verify TLBI`
- `%s: The GMMU TLBI verification register should be 8B-aligned`
- `%s: UAT Dekker gate acquisition timed out after %llu ns (spun for %llu cycles)`
- `%s: UAT Dekker lock acquisition timed out after %llu ns (spun for %llu cycles)`
- `%s: dart %p (%s:%u): Inconsistent unganged clock protection configuration`
- `%s: dart %p (%s:%u): relaxed_rw_protections and allow_pte_remap are not supported together`
- `%s: gmmu-tlbi-verification-bit (%llu) is unset or out of range [0, 63]`
- `%s: unexpected size %u for property '%s'`
- `%s: verify-gmmu-tlbis-at-sync is enabled but gmmu-tlbi-verification-reg is not set`
- `'87@`
- `(%@6`
- `(&dart_gapf_ungang_map[state->gapf_ungang_map_index].lock)`
- `()79d`
- `(M@8(.`
- `(k!l`
- `)Qiy*`
- `)Qiyi`
- `)w9H`
- `*!Y9`
