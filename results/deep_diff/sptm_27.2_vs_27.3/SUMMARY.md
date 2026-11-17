# Deep SPTM diff: 27.2rel vs 27.3

| | 27.2rel | 27.3 |
| file | `results/sptm_firmware_extract/27.3_24C5037i/sptm_24B119.bin` | `results/sptm_firmware_extract/27.3_24C5037i/sptm_24C5037i.bin` |
| size | 1212448 | 1212448 |
| sha256 | `a29fbc4f54c10888e25372a47410669b9857787adbee4feac3af37f15701d083` | `caee8447264a644e31ea2e729dde3b1c74d19dc1ed547b29bfaa6b3d2ef2106e` |
| UUID | `d7ce35b7c6513b77a0171ca621cc00fa` | `e0458013a25f33929b8e2454c3f7a069` |

| byte-identical | no (347673 differing bytes) | |

## Segment fingerprints

| segment | old sha256 (16) | new sha256 (16) | diff bytes |
|---------|-----------------|-----------------|------------|
| `__BOOTDATA` | `3a3ed164e42500a1` | `3a3ed164e42500a1` | 0 |
| `__DATA` | `4fb8077188dc6ebe` | `433f68aab707440b` | 6 ** |
| `__DATA_CONST` | `75522e9702b00498` | `7ec707e42458bccb` | 979 ** |
| `__LAST` | `95249651d30263d4` | `95249651d30263d4` | 0 |
| `__LATE_CONST` | `7f92a4b46ef7d05d` | `e11335cfbe04d5e1` | 435 ** |
| `__LINKEDIT` | `810e4be4be068edf` | `810e4be4be068edf` | 0 |
| `__TEXT` | `8c1d9277aa16cce8` | `b70f6fb0f3b366a7` | 76165 ** |
| `__TEXT_EXEC` | `e0f8c6c4275250fe` | `3bb97bf0e87fcf44` | 270088 ** |

## Section fingerprints (every section)

Sections total: 14; changed: 5

| seg | sect | diff bytes |
|-----|------|------------|
| `__TEXT_EXEC` | `__text` | 270195 |
| `__TEXT` | `__cstring` | 74846 |
| `__DATA_CONST` | `__const` | 979 |
| `__LATE_CONST` | `__late_const` | 435 |
| `__DATA` | `__auth_ptr` | 6 |

## Strings (ASCII ≥4)

| | count |
| only 27.2rel | 16 |
| only 27.3 | 24 |
| same text, different offset(s) | 2775 |

Full lists: `results/deep_diff/sptm_27.2_vs_27.3/strings_only_old.txt`, `results/deep_diff/sptm_27.2_vs_27.3/strings_only_new.txt`, `strings_offset_moved.json`.

### String taxonomy (asymmetric only)

**Only 27.2rel:**
- `path_/Library`: 3
- `format_%`: 1
- `short_le8`: 11
- `other`: 1

**Only 27.3:**
- `SPTM_FUNCTIONID_`: 1
- `path_/Library`: 3
- `format_%`: 3
- `short_le8`: 12
- `other`: 5

#### SPTM_FUNCTIONID_
- only 27.3: `['SPTM_FUNCTIONID_REMAP_REGION_RNX']`

### Diagnostic format strings: 1 removed, 3 added

See `results/deep_diff/sptm_27.2_vs_27.3/format_strings_only_*.txt`.

- [new] `%s(%s:%d) - papt_start(%#llx), num_mappings(%u), flags(%#x)`
- [new] `%s: (range %s): no primary range found for requested alias at phys %p, size %u`
- [new] `%s: (range %s): reserved VA range must not have a physical address`

- [removed] `%s: dart %p (%s:%u): SID %u leaf page table flags present in level %hhu page table entry %#zx: 0x%016llx`

## __TEXT_EXEC diff runs

Total differing bytes in segment: 270088 (13216 runs). Full list: `results/deep_diff/sptm_27.2_vs_27.3/text_exec_diff_runs.json`.

Top 25 runs by length:

| exec+off | length |
|----------|--------|
| `0x33c78` | `0x222` (546) |
| `0x340ac` | `0x219` (537) |
| `0x4c58e` | `0x148` (328) |
| `0x5159b` | `0xf7` (247) |
| `0x37294` | `0xf6` (246) |
| `0x56e99` | `0xf6` (246) |
| `0x342c6` | `0xe8` (232) |
| `0x416b7` | `0xe2` (226) |
| `0x39fb6` | `0xd8` (216) |
| `0x2c994` | `0xc7` (199) |
| `0x48ee3` | `0xc7` (199) |
| `0x2687b` | `0xc2` (194) |
| `0x4bd89` | `0xc2` (194) |
| `0x29893` | `0xbe` (190) |
| `0x4f370` | `0xbd` (189) |
| `0x4dd9b` | `0xbb` (187) |
| `0x4de57` | `0xbb` (187) |
| `0x37a9c` | `0xb7` (183) |
| `0x5cc31` | `0xb5` (181) |
| `0x55c3d` | `0xb2` (178) |
| `0x54d16` | `0xb0` (176) |
| `0x41d84` | `0xae` (174) |
| `0x51358` | `0xaa` (170) |
| `0x38f53` | `0xa9` (169) |
| `0x5076a` | `0xa8` (168) |
