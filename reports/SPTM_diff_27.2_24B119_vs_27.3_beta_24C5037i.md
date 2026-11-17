# SPTM diff: 27.2 release 24B119 vs 27.3 beta 24C5037i

## Images
| | 27.2 release 24B119 | 27.3 beta 24C5037i |
|---|---|---|
| path | `/path/to/sptm-lab/iPhone14,6_27.2_24B119_Restore.ipsw` | `/path/to/sptm-lab/iPhone14,6_27.3_24C5037i_Restore.ipsw` |
| size | 1212448 | 1212448 |
| sha256 | `a29fbc4f54c10888e25372a47410669b9857787adbee4feac3af37f15701d083` | `caee8447264a644e31ea2e729dde3b1c74d19dc1ed547b29bfaa6b3d2ef2106e` |
| byte-identical | no | |
| differing bytes | 347673 | |

| build string | `SPTM-820.40.24|2026-10-03:14:50:35.671934|` | `SPTM-820.60.12|2026-10-24:01:08:56.464194|` |

## VIOLATION_* (string delta)

- **Only 27.2 release 24B119:** (none)
- **Only 27.3 beta 24C5037i:** (none)

## Security-relevant string deltas

## Other notable strings (first 30 per side)

**27.2 release 24B119 only:**
- `%s: dart %p (%s:%u): SID %u leaf page table flags present in level %hhu page table entry %#zx: 0x%016llx`
- `9kA2`
- `@9),`
- `@9H1`
- `@9i/`
- `BA6H`
- `C@9I`
- `D@9h`
- `L#@9`
- `Q7D)`
- `SPTM-820.40.24|2026-10-03:14:50:35.671934|`
- `Tm!@`
- `o9(+`

**27.3 beta 24C5037i only:**
- `"@9q `
- `%s(%s:%d) - papt_start(%#llx), num_mappings(%u), flags(%#x)`
- `%s: (range %s): no primary range found for requested alias at phys %p, size %u`
- `%s: (range %s): reserved VA range must not have a physical address`
- `)Qiyi`
- `1@9i`
- `8kA3`
- `@9H2`
- `@9i0`
- `BA6(`
- `D)`$`
- `D@9H`
- `L@9h`
- `SPTM-820.60.12|2026-10-24:01:08:56.464194|`
- `SPTM_FUNCTIONID_REMAP_REGION_RNX`
- `X6I)A`
- `eR9c`
- `sptm_prepare_region_for_remapping`
- `sptm_remap_region_rnx`
- `target_papt.num_mappings`
- `target_papt.start`
