# Deep SPTM diff: 27.0.1 vs 27.2beta

| | 27.0.1 | 27.2beta |
| file | `sptm_27.0.1.bin` | `sptm_27.2.bin` |
| size | 1196064 | 1212448 |
| sha256 | `92f1f932d0a5bc8b2c47c2b7764f319f9575a04ccb387cc70c3a4d28a2f196e8` | `6286607ca0b2d24e7c4f7b3cc0e3e7382df508250c2d1226f973289056640359` |
| UUID | `eb8f02656796399d8ba488f1dc626ac5` | `6696ff80871d35fab72457c4d288b223` |

| byte-identical | no (size delta +16384) | |

## Segment fingerprints

| segment | old sha256 (16) | new sha256 (16) | diff bytes |
|---------|-----------------|-----------------|------------|
| `__BOOTDATA` | `3a3ed164e42500a1` | `3a3ed164e42500a1` | 0 |
| `__DATA` | `0735f4b46d33b28b` | `4fb8077188dc6ebe` | 3 ** |
| `__DATA_CONST` | `8cd8a7f7d9f7676b` | `9be3f1c8e07c2a9f` | 3169 ** |
| `__LAST` | `95249651d30263d4` | `95249651d30263d4` | 0 |
| `__LATE_CONST` | `7b0f6501791e1d52` | `7461981f74fd9467` | 464 ** |
| `__LINKEDIT` | `810e4be4be068edf` | `810e4be4be068edf` | 0 |
| `__TEXT` | `17013a7fc8ac2032` | `4ade91447e097e14` | 81444 ** |
| `__TEXT_EXEC` | `ad2b109d810261de` | `454a359b353441dc` | 310486 ** |

## Section fingerprints (every section)

Sections total: 14; changed: 7

| seg | sect | diff bytes |
|-----|------|------------|
| `__TEXT_EXEC` | `__text` | 289024 |
| `__TEXT` | `__cstring` | 80130 |
| `__DATA_CONST` | `__const` | 3182 |
| `__LATE_CONST` | `__late_const` | 464 |
| `__TEXT_EXEC` | `__exc` | 9 |
| `__DATA` | `__auth_ptr` | 3 |
| `__TEXT` | `__chain_starts` | 1 |

## Strings (ASCII ≥4)

| | count |
| only 27.0.1 | 47 |
| only 27.2beta | 107 |
| same text, different offset(s) | 2886 |

Full lists: `results/deep_diff/sptm_27.0.1_vs_27.2beta/strings_only_old.txt`, `results/deep_diff/sptm_27.0.1_vs_27.2beta/strings_only_new.txt`, `strings_offset_moved.json`.

### String taxonomy (asymmetric only)

**Only 27.0.1:**
- `path_/Library`: 3
- `format_%`: 1
- `short_le8`: 41
- `other`: 2

**Only 27.2beta:**
- `VIOLATION_`: 2
- `path_/Library`: 3
- `format_%`: 10
- `short_le8`: 78
- `other`: 14

#### VIOLATION_
- only 27.2beta: `['VIOLATION_NVME_ILLEGAL_HIBERNATION_QUEUE_LATCH', 'VIOLATION_T8110_DART_UNGANG_GAPF_RACE']`

### Diagnostic format strings: 1 removed, 10 added

See `results/deep_diff/sptm_27.0.1_vs_27.2beta/format_strings_only_*.txt`.

- [new] `%s(%s:%d) - fte(%p), new_type(%s), page_flags(%u), read_refcnt(%d) iommu_read_refcnt(%u)`
- [new] `%s: %s: iommu_read_refcnt (0x%hhx) > read_refcnt(0x%x) for FTE %p`
- [new] `%s: Failed to verify TLBI`
- [new] `%s: The GMMU TLBI verification register should be 8B-aligned`
- [new] `%s: UAT Dekker gate acquisition timed out after %llu ns (spun for %llu cycles)`
- [new] `%s: UAT Dekker lock acquisition timed out after %llu ns (spun for %llu cycles)`
- [new] `%s: dart %p (%s:%u): relaxed_rw_protections and allow_pte_remap are not supported together`
- [new] `%s: gmmu-tlbi-verification-bit (%llu) is unset or out of range [0, 63]`
- [new] `%s: unexpected size %u for property '%s'`
- [new] `%s: verify-gmmu-tlbis-at-sync is enabled but gmmu-tlbi-verification-reg is not set`

- [removed] `%s(%s:%d) - fte(%p), new_type(%s), page_flags(%u), read_refcnt(%d)`

## __TEXT_EXEC diff runs

Total differing bytes in segment: 294102 (13803 runs). Full list: `results/deep_diff/sptm_27.0.1_vs_27.2beta/text_exec_diff_runs.json`.

Top 25 runs by length:

| exec+off | length |
|----------|--------|
| `0x5d038` | `0xfc8` (4040) |
| `0x5c38b` | `0x475` (1141) |
| `0x1f783` | `0x207` (519) |
| `0x5c228` | `0x123` (291) |
| `0x433c5` | `0x111` (273) |
| `0x33c7b` | `0x103` (259) |
| `0x4a953` | `0xff` (255) |
| `0x59bd3` | `0xef` (239) |
| `0x1fdba` | `0xec` (236) |
| `0x2dc48` | `0xd7` (215) |
| `0x2c2b8` | `0xd5` (213) |
| `0x369fc` | `0xd3` (211) |
| `0x40fd3` | `0xd2` (210) |
| `0x33a3f` | `0xd0` (208) |
| `0x35bbc` | `0xce` (206) |
| `0x507e3` | `0xc7` (199) |
| `0x4922b` | `0xc6` (198) |
| `0x4bd9a` | `0xc4` (196) |
| `0x36155` | `0xbd` (189) |
| `0x213e3` | `0xbb` (187) |
| `0x4d397` | `0xbb` (187) |
| `0x50dd0` | `0xba` (186) |
| `0x2a77f` | `0xb9` (185) |
| `0x31ee3` | `0xb5` (181) |
| `0x24f7b` | `0xb3` (179) |
