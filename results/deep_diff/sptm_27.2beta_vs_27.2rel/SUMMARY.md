# Deep SPTM diff: 27.2beta vs 27.2rel

| | 27.2beta | 27.2rel |
| file | `sptm_27.2.bin` | `results/sptm_firmware_extract/sptm_24B119.bin` |
| size | 1212448 | 1212448 |
| sha256 | `6286607ca0b2d24e7c4f7b3cc0e3e7382df508250c2d1226f973289056640359` | `a29fbc4f54c10888e25372a47410669b9857787adbee4feac3af37f15701d083` |
| UUID | `6696ff80871d35fab72457c4d288b223` | `d7ce35b7c6513b77a0171ca621cc00fa` |

| byte-identical | no (275953 differing bytes) | |

## Segment fingerprints

| segment | old sha256 (16) | new sha256 (16) | diff bytes |
|---------|-----------------|-----------------|------------|
| `__BOOTDATA` | `3a3ed164e42500a1` | `3a3ed164e42500a1` | 0 |
| `__DATA` | `4fb8077188dc6ebe` | `4fb8077188dc6ebe` | 0 |
| `__DATA_CONST` | `9be3f1c8e07c2a9f` | `75522e9702b00498` | 798 ** |
| `__LAST` | `95249651d30263d4` | `95249651d30263d4` | 0 |
| `__LATE_CONST` | `7461981f74fd9467` | `7f92a4b46ef7d05d` | 410 ** |
| `__LINKEDIT` | `810e4be4be068edf` | `810e4be4be068edf` | 0 |
| `__TEXT` | `4ade91447e097e14` | `8c1d9277aa16cce8` | 43528 ** |
| `__TEXT_EXEC` | `454a359b353441dc` | `e0f8c6c4275250fe` | 231217 ** |

## Section fingerprints (every section)

Sections total: 14; changed: 4

| seg | sect | diff bytes |
|-----|------|------------|
| `__TEXT_EXEC` | `__text` | 231368 |
| `__TEXT` | `__cstring` | 42090 |
| `__DATA_CONST` | `__const` | 798 |
| `__LATE_CONST` | `__late_const` | 410 |

## Strings (ASCII ≥4)

| | count |
| only 27.2beta | 19 |
| only 27.2rel | 26 |
| same text, different offset(s) | 1733 |

Full lists: `results/deep_diff/sptm_27.2beta_vs_27.2rel/strings_only_old.txt`, `results/deep_diff/sptm_27.2beta_vs_27.2rel/strings_only_new.txt`, `strings_offset_moved.json`.

### String taxonomy (asymmetric only)

**Only 27.2beta:**
- `path_/Library`: 3
- `short_le8`: 15
- `other`: 1

**Only 27.2rel:**
- `path_/Library`: 3
- `format_%`: 1
- `short_le8`: 19
- `other`: 3

### Diagnostic format strings: 0 removed, 2 added

See `results/deep_diff/sptm_27.2beta_vs_27.2rel/format_strings_only_*.txt`.

- [new] `%79)!`
- [new] `%s: dart %p (%s:%u): Inconsistent unganged clock protection configuration`


## __TEXT_EXEC diff runs

Total differing bytes in segment: 231217 (11238 runs). Full list: `results/deep_diff/sptm_27.2beta_vs_27.2rel/text_exec_diff_runs.json`.

Top 25 runs by length:

| exec+off | length |
|----------|--------|
| `0x43a04` | `0x116` (278) |
| `0x5c1dc` | `0x100` (256) |
| `0x50d3f` | `0xe8` (232) |
| `0x4dc33` | `0xe6` (230) |
| `0x4336c` | `0xe3` (227) |
| `0x45c98` | `0xe3` (227) |
| `0x50c63` | `0xdb` (219) |
| `0x34093` | `0xc5` (197) |
| `0x56ac4` | `0xc2` (194) |
| `0x57f3f` | `0xc0` (192) |
| `0x39728` | `0xbd` (189) |
| `0x4b389` | `0xbc` (188) |
| `0x370b4` | `0xb9` (185) |
| `0x5aa01` | `0xb9` (185) |
| `0x3394f` | `0xb7` (183) |
| `0x5c7ed` | `0xb5` (181) |
| `0x4d973` | `0xb3` (179) |
| `0x2a974` | `0xae` (174) |
| `0x5123f` | `0xad` (173) |
| `0x57086` | `0xad` (173) |
| `0x4984d` | `0xac` (172) |
| `0x524dd` | `0xac` (172) |
| `0x336a3` | `0xab` (171) |
| `0x56edd` | `0xaa` (170) |
| `0x5aff1` | `0xa9` (169) |
