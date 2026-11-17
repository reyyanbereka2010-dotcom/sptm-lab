# Deep SPTM diff: 27.0.1 vs 27.2rel

| | 27.0.1 | 27.2rel |
| file | `sptm_27.0.1.bin` | `results/sptm_firmware_extract/sptm_24B119.bin` |
| size | 1196064 | 1212448 |
| sha256 | `92f1f932d0a5bc8b2c47c2b7764f319f9575a04ccb387cc70c3a4d28a2f196e8` | `a29fbc4f54c10888e25372a47410669b9857787adbee4feac3af37f15701d083` |
| UUID | `eb8f02656796399d8ba488f1dc626ac5` | `d7ce35b7c6513b77a0171ca621cc00fa` |

| byte-identical | no (size delta +16384) | |

## Segment fingerprints

| segment | old sha256 (16) | new sha256 (16) | diff bytes |
|---------|-----------------|-----------------|------------|
| `__BOOTDATA` | `3a3ed164e42500a1` | `3a3ed164e42500a1` | 0 |
| `__DATA` | `0735f4b46d33b28b` | `4fb8077188dc6ebe` | 3 ** |
| `__DATA_CONST` | `8cd8a7f7d9f7676b` | `75522e9702b00498` | 3174 ** |
| `__LAST` | `95249651d30263d4` | `95249651d30263d4` | 0 |
| `__LATE_CONST` | `7b0f6501791e1d52` | `7f92a4b46ef7d05d` | 464 ** |
| `__LINKEDIT` | `810e4be4be068edf` | `810e4be4be068edf` | 0 |
| `__TEXT` | `17013a7fc8ac2032` | `8c1d9277aa16cce8` | 81719 ** |
| `__TEXT_EXEC` | `ad2b109d810261de` | `e0f8c6c4275250fe` | 311339 ** |

## Section fingerprints (every section)

Sections total: 14; changed: 7

| seg | sect | diff bytes |
|-----|------|------------|
| `__TEXT_EXEC` | `__text` | 291184 |
| `__TEXT` | `__cstring` | 80429 |
| `__DATA_CONST` | `__const` | 3187 |
| `__LATE_CONST` | `__late_const` | 464 |
| `__TEXT_EXEC` | `__exc` | 9 |
| `__DATA` | `__auth_ptr` | 3 |
| `__TEXT` | `__chain_starts` | 1 |

## Strings (ASCII ≥4)

| | count |
| only 27.0.1 | 54 |
| only 27.2rel | 121 |
| same text, different offset(s) | 2879 |

Full lists: `results/deep_diff/sptm_27.0.1_vs_27.2rel/strings_only_old.txt`, `results/deep_diff/sptm_27.0.1_vs_27.2rel/strings_only_new.txt`, `strings_offset_moved.json`.

### String taxonomy (asymmetric only)

**Only 27.0.1:**
- `path_/Library`: 3
- `format_%`: 1
- `short_le8`: 48
- `other`: 2

**Only 27.2rel:**
- `VIOLATION_`: 2
- `path_/Library`: 3
- `format_%`: 11
- `short_le8`: 89
- `other`: 16

#### VIOLATION_
- only 27.2rel: `['VIOLATION_NVME_ILLEGAL_HIBERNATION_QUEUE_LATCH', 'VIOLATION_T8110_DART_UNGANG_GAPF_RACE']`

### Diagnostic format strings: 1 removed, 12 added

See `results/deep_diff/sptm_27.0.1_vs_27.2rel/format_strings_only_*.txt`.

- [new] `%79)!`
- [new] `%s(%s:%d) - fte(%p), new_type(%s), page_flags(%u), read_refcnt(%d) iommu_read_refcnt(%u)`
- [new] `%s: %s: iommu_read_refcnt (0x%hhx) > read_refcnt(0x%x) for FTE %p`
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

## __TEXT_EXEC diff runs

Total differing bytes in segment: 294955 (13513 runs). Full list: `results/deep_diff/sptm_27.0.1_vs_27.2rel/text_exec_diff_runs.json`.

Top 25 runs by length:

| exec+off | length |
|----------|--------|
| `0x5d038` | `0xfc8` (4040) |
| `0x5c129` | `0x20d` (525) |
| `0x1f783` | `0x207` (519) |
| `0x36157` | `0xf8` (248) |
| `0x1fdba` | `0xec` (236) |
| `0x2f8db` | `0xeb` (235) |
| `0x42658` | `0xe4` (228) |
| `0x4eeac` | `0xde` (222) |
| `0x34590` | `0xd5` (213) |
| `0x2faef` | `0xd3` (211) |
| `0x4391b` | `0xcf` (207) |
| `0x5bfff` | `0xcf` (207) |
| `0x42dbb` | `0xcd` (205) |
| `0x42f51` | `0xcd` (205) |
| `0x4b7ff` | `0xc5` (197) |
| `0x3a145` | `0xc4` (196) |
| `0x2e9d4` | `0xbf` (191) |
| `0x2deb5` | `0xbd` (189) |
| `0x213e3` | `0xbb` (187) |
| `0x3671f` | `0xbb` (187) |
| `0x4243f` | `0xbb` (187) |
| `0x432d7` | `0xb7` (183) |
| `0x41edb` | `0xb3` (179) |
| `0x2a99b` | `0xaf` (175) |
| `0x3316f` | `0xaf` (175) |
