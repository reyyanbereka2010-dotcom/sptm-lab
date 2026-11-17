# SPTM diff: 27.2 beta 24B5099f vs 27.2 release 24B119

## Images
| | 27.2 beta 24B5099f | 27.2 release 24B119 |
|---|---|---|
| path | `/path/to/sptm-lab/results/sptm_firmware_extract/sptm_24B5099f.bin` | `/path/to/sptm-lab/results/sptm_firmware_extract/sptm_24B119.bin` |
| size | 1212448 | 1212448 |
| sha256 | `6286607ca0b2d24e7c4f7b3cc0e3e7382df508250c2d1226f973289056640359` | `a29fbc4f54c10888e25372a47410669b9857787adbee4feac3af37f15701d083` |
| byte-identical | no | |
| differing bytes | 275953 | |

| build string | `SPTM-820.40.23|2026-09-27:19:59:11.633384|` | `SPTM-820.40.24|2026-10-03:14:50:35.671934|` |

## VIOLATION_* (string delta)

- **Only 27.2 beta 24B5099f:** (none)
- **Only 27.2 release 24B119:** (none)

## Security-relevant string deltas

### `UNGANG`
- [27.2 release 24B119] `%s: dart %p (%s:%u): Inconsistent unganged clock protection configuration`
- [27.2 release 24B119] `(&dart_gapf_ungang_map[state->gapf_ungang_map_index].lock)`

### `GAPF`
- [27.2 release 24B119] `(&dart_gapf_ungang_map[state->gapf_ungang_map_index].lock)`

### `clock protection`
- [27.2 release 24B119] `%s: dart %p (%s:%u): Inconsistent unganged clock protection configuration`

### `ungang`
- [27.2 release 24B119] `%s: dart %p (%s:%u): Inconsistent unganged clock protection configuration`
- [27.2 release 24B119] `(&dart_gapf_ungang_map[state->gapf_ungang_map_index].lock)`

## Other notable strings (first 30 per side)

**27.2 beta 24B5099f only:**
- `(M@8( `
- `(k!%`
- `(ka-`
- `6hBp9H`
- `@y?!*k`
- `R)k(8>`
- `SPTM-820.40.23|2026-09-27:19:59:11.633384|`
- `Th"p9`
- `Th:p9hI`
- `ThNp9`
- `V09uA`
- `hKA6h`
- `iZp9`
- `o9Hq`
- `o9iG`
- `o9mi`

**27.2 release 24B119 only:**
- `%79)!`
- `%s: dart %p (%s:%u): Inconsistent unganged clock protection configuration`
- `(&dart_gapf_ungang_map[state->gapf_ungang_map_index].lock)`
- `(M@8(.`
- `(k!l`
- `6hBp9H"`
- `@x)*`
- `R)k(8;`
- `SPTM-820.40.24|2026-10-03:14:50:35.671934|`
- `T_y,`
- `Th"p9(`
- `Th:p9`
- `ThBp9`
- `ThBp9h`
- `ThNp9(r`
- `hBp9(`
- `hBp9h`
- `hKA6H`
- `iZp9)`
- `jZp9J`
- `kZp9k`
- `o9(n`
- `sptm_t8110dart_skip_disable_clock_protection_write`
