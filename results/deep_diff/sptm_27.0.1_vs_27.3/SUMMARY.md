# Deep SPTM diff: 27.0.1 vs 27.3

| | 27.0.1 | 27.3 |
| file | `sptm_27.0.1.bin` | `results/sptm_firmware_extract/27.3_24C5037i/sptm_24C5037i.bin` |
| size | 1196064 | 1212448 |
| sha256 | `92f1f932d0a5bc8b2c47c2b7764f319f9575a04ccb387cc70c3a4d28a2f196e8` | `caee8447264a644e31ea2e729dde3b1c74d19dc1ed547b29bfaa6b3d2ef2106e` |
| UUID | `eb8f02656796399d8ba488f1dc626ac5` | `e0458013a25f33929b8e2454c3f7a069` |

| byte-identical | no (size delta +16384) | |

## Segment fingerprints

| segment | old sha256 (16) | new sha256 (16) | diff bytes |
|---------|-----------------|-----------------|------------|
| `__BOOTDATA` | `3a3ed164e42500a1` | `3a3ed164e42500a1` | 0 |
| `__DATA` | `0735f4b46d33b28b` | `433f68aab707440b` | 6 ** |
| `__DATA_CONST` | `8cd8a7f7d9f7676b` | `7ec707e42458bccb` | 3188 ** |
| `__LAST` | `95249651d30263d4` | `95249651d30263d4` | 0 |
| `__LATE_CONST` | `7b0f6501791e1d52` | `e11335cfbe04d5e1` | 462 ** |
| `__LINKEDIT` | `810e4be4be068edf` | `810e4be4be068edf` | 0 |
| `__TEXT` | `17013a7fc8ac2032` | `b70f6fb0f3b366a7` | 81926 ** |
| `__TEXT_EXEC` | `ad2b109d810261de` | `3bb97bf0e87fcf44` | 316158 ** |

## Section fingerprints (every section)

Sections total: 14; changed: 7

| seg | sect | diff bytes |
|-----|------|------------|
| `__TEXT_EXEC` | `__text` | 296062 |
| `__TEXT` | `__cstring` | 80672 |
| `__DATA_CONST` | `__const` | 3201 |
| `__LATE_CONST` | `__late_const` | 462 |
| `__TEXT_EXEC` | `__exc` | 9 |
| `__DATA` | `__auth_ptr` | 6 |
| `__TEXT` | `__chain_starts` | 1 |

## Strings (ASCII ≥4)

| | count |
| only 27.0.1 | 63 |
| only 27.3 | 138 |
| same text, different offset(s) | 2875 |

Full lists: `results/deep_diff/sptm_27.0.1_vs_27.3/strings_only_old.txt`, `results/deep_diff/sptm_27.0.1_vs_27.3/strings_only_new.txt`, `strings_offset_moved.json`.

### String taxonomy (asymmetric only)

**Only 27.0.1:**
- `path_/Library`: 3
- `format_%`: 2
- `short_le8`: 56
- `other`: 2

**Only 27.3:**
- `VIOLATION_`: 2
- `SPTM_FUNCTIONID_`: 1
- `path_/Library`: 3
- `format_%`: 14
- `short_le8`: 98
- `other`: 20

#### VIOLATION_
- only 27.3: `['VIOLATION_NVME_ILLEGAL_HIBERNATION_QUEUE_LATCH', 'VIOLATION_T8110_DART_UNGANG_GAPF_RACE']`

#### SPTM_FUNCTIONID_
- only 27.3: `['SPTM_FUNCTIONID_REMAP_REGION_RNX']`

### Diagnostic format strings: 2 removed, 15 added

See `results/deep_diff/sptm_27.0.1_vs_27.3/format_strings_only_*.txt`.

- [new] `%79)!`
- [new] `%s(%s:%d) - fte(%p), new_type(%s), page_flags(%u), read_refcnt(%d) iommu_read_refcnt(%u)`
- [new] `%s(%s:%d) - papt_start(%#llx), num_mappings(%u), flags(%#x)`
- [new] `%s: %s: iommu_read_refcnt (0x%hhx) > read_refcnt(0x%x) for FTE %p`
- [new] `%s: (range %s): no primary range found for requested alias at phys %p, size %u`
- [new] `%s: (range %s): reserved VA range must not have a physical address`
- [new] `%s: Failed to verify TLBI`
- [new] `%s: The GMMU TLBI verification register should be 8B-aligned`
- [new] `%s: UAT Dekker gate acquisition timed out after %llu ns (spun for %llu cycles)`
- [new] `%s: UAT Dekker lock acquisition timed out after %llu ns (spun for %llu cycles)`
- [new] `%s: dart %p (%s:%u): Inconsistent unganged clock protection configuration`
- [new] `%s: dart %p (%s:%u): relaxed_rw_protections and allow_pte_remap are not supported together`
- [new] `%s: gmmu-tlbi-verification-bit (%llu) is unset or out of range [0, 63]`
- [new] `%s: unexpected size %u for property '%s'`
- [new] `%s: verify-gmmu-tlbis-at-sync is enabled but gmmu-tlbi-verification-reg is not set`

- [removed] `%s(%s:%d) - fte(%p), new_type(%s), page_flags(%u), read_refcnt(%d)`
- [removed] `%s: dart %p (%s:%u): SID %u leaf page table flags present in level %hhu page table entry %#zx: 0x%016llx`

## __TEXT_EXEC diff runs

Total differing bytes in segment: 299774 (13547 runs). Full list: `results/deep_diff/sptm_27.0.1_vs_27.3/text_exec_diff_runs.json`.

Top 25 runs by length:

| exec+off | length |
|----------|--------|
| `0x5d038` | `0xfc8` (4040) |
| `0x5c56d` | `0x20d` (525) |
| `0x4bcf6` | `0x191` (401) |
| `0x5c3b9` | `0x159` (345) |
| `0x4d59f` | `0x106` (262) |
| `0x521d8` | `0x106` (262) |
| `0x436d2` | `0xfb` (251) |
| `0x4c56b` | `0xf5` (245) |
| `0x2cc57` | `0xf3` (243) |
| `0x2f5a7` | `0xf3` (243) |
| `0x2c580` | `0xf1` (241) |
| `0x1fdd7` | `0xe3` (227) |
| `0x223a4` | `0xde` (222) |
| `0x2d43b` | `0xcf` (207) |
| `0x39067` | `0xc8` (200) |
| `0x33234` | `0xc6` (198) |
| `0x4ab4c` | `0xc4` (196) |
| `0x2da8f` | `0xbf` (191) |
| `0x564cf` | `0xbf` (191) |
| `0x22483` | `0xbe` (190) |
| `0x47584` | `0xbe` (190) |
| `0x538f7` | `0xb8` (184) |
| `0x43486` | `0xb7` (183) |
| `0x29948` | `0xb5` (181) |
| `0x5cc31` | `0xb5` (181) |
