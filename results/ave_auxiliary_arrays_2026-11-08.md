# AppleAVE2 auxiliary-array reachability recheck — 2026-11-08

Target: iPhone14,6 / A15 / iOS 27.0.1 / build 24A446.  The helper was rebuilt,
installed, relaunched, and checked after every live probe.

## Static comparison

The 24A446 AppleAVE2 configuration printer contains the following fields:

- `HEVCAuxiliaryIDs`: count at `pInfo+0x534`, array at `pInfo+0x538`
- `HEVCAuxiliaryLayerIDs`: count at `pInfo+0x558`, array at `pInfo+0x55c`
- `AuxiliaryLayerProperties`: count at `pInfo+0x57c`, array at `pInfo+0x580`

The paired 24B119 printer is the same loop family with the structure fields
shifted by 8 bytes (`0x53c/0x560/0x584`); the printer itself does not add a
count bound. The nearby 27.2 `AVE_Client_CheckInfo` changes add bounds to
other `pInfo` fields and to the fixed-size record table at `pInfo+0x4350`.

## Live VideoToolbox path

The helper command `ave hevc-props` creates a fresh hardware HEVC session for
each count, sets both accepted array properties, copies them back, prepares,
and submits one NV12 frame.

| array length | setter/copy result | prepare/encode | AppleAVE2 log |
|---:|---|---|---|
| 3 | `0 / 0`, count 3 | `0 / 0` | count and elements 1..3 |
| 4 | `0 / 0`, count 4 | `0 / 0` | count and elements 1..4 |
| 8 | `0 / 0`, count 8 | `0 / 0` | count and elements 1..8 |
| 16 | `-12900 / 0`, count 0 | prepare 0, no array reachability | rejected by VideoToolbox |

The kernel log showed the exact `HEVCAuxiliaryIDs` and
`HEVCAuxiliaryLayerIDs` counts and values for lengths 3, 4, and 8. The
`AuxiliaryLayerProperties` trial, using one profile/width/height dictionary,
returned `-12900` and did not reach the kernel.

Final identity after the sweep:

```text
uid=501(mobile) euid=501(mobile) gid=501(mobile)
```

## Result

This establishes a real app → VideoToolbox → videocodecd → AppleAVE2 path for
two bounded auxiliary arrays. It does not expose the DPB record table, an
out-of-bounds write, kernel read/write, credential mutation, or uid 0. The
count-overflow route is closed at the observed public boundary (maximum
accepted length 8), and the structured auxiliary-record property is rejected.
