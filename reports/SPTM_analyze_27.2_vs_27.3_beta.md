# SPTM analyze delta: 27.2 24B119 vs 27.3 beta 24C5037i

| | 27.2 24B119 | 27.3 beta 24C5037i |
| size | 1212448 | 1212448 |
| sha256 | `a29fbc4f54c10888e25372a47410669b9857787adbee4feac3af37f15701d083` | `caee8447264a644e31ea2e729dde3b1c74d19dc1ed547b29bfaa6b3d2ef2106e` |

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
| `__TEXT_EXEC` | 409600 | 409600 |

## VIOLATION_* delta

- Only 27.2 24B119: (none)
- Only 27.3 beta 24C5037i: (none)

## SPTM_FUNCTIONID_* (first-seen order)

- 27.2 24B119: 40 ids
- 27.3 beta 24C5037i: 41 ids
- **New in 27.3 beta 24C5037i:** `['SPTM_FUNCTIONID_REMAP_REGION_RNX']`

## Keyword string deltas (symmetric difference)

### `remap` (3 asymmetric strings)
- [27.3 beta 24C5037i] `SPTM_FUNCTIONID_REMAP_REGION_RNX`
- [27.3 beta 24C5037i] `sptm_prepare_region_for_remapping`
- [27.3 beta 24C5037i] `sptm_remap_region_rnx`

### `papt` (3 asymmetric strings)
- [27.3 beta 24C5037i] `%s(%s:%d) - papt_start(%#llx), num_mappings(%u), flags(%#x)`
- [27.3 beta 24C5037i] `target_papt.num_mappings`
- [27.3 beta 24C5037i] `target_papt.start`

### `alias` (1 asymmetric strings)
- [27.3 beta 24C5037i] `%s: (range %s): no primary range found for requested alias at phys %p, size %u`

## __TEXT_EXEC code delta

- differing bytes in exec slice: **270088** / 409600

| exec+offset | file offset | length |
|-------------|-------------|--------|
| `0x33c78` | `0xc7c78` | `0x222` |
| `0x340ac` | `0xc80ac` | `0x219` |
| `0x4c58e` | `0xe058e` | `0x148` |
| `0x5159b` | `0xe559b` | `0xf7` |
| `0x37294` | `0xcb294` | `0xf6` |
| `0x56e99` | `0xeae99` | `0xf6` |
| `0x342c6` | `0xc82c6` | `0xe8` |
| `0x416b7` | `0xd56b7` | `0xe2` |
| `0x39fb6` | `0xcdfb6` | `0xd8` |
| `0x2c994` | `0xc0994` | `0xc7` |
| `0x48ee3` | `0xdcee3` | `0xc7` |
| `0x2687b` | `0xba87b` | `0xc2` |

## Pinned VA windows (27.2+ layout)

| site | VA | same 32 B |
|------|-----|-----------|
| unmap_drain | `0xfffffff0270ad8f0` | yes |
| gate_helper | `0xfffffff0270b0eb8` | yes |
| sptm_retype | `0xfffffff0270e96f8` | **no** |
| iommu_refcnt_add | `0xfffffff0270e0884` | **no** |
| retype_eligibility_gate | `0xfffffff0270dd084` | **no** |

- `sptm_remap_region_rnx` in NEW @ file `0x29d0`
- `sptm_prepare_region_for_remapping` in NEW @ file `0x2d63`
- `iommu_read_refcnt` in NEW @ file `0xf668`
