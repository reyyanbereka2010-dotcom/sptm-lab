# Continued driver / kernel R-W hunt — MiPhone

Target: iPhone14,6 (A15, iPhone SE 3), iOS 27.0.1 / 24A446. The helper
remained a sandboxed uid-501 process throughout.

## AVE / VideoToolbox

The live helper ran `ave hevc-props` and `ave hevc`.

- `HEVCAuxiliaryIDs` and `HEVCAuxiliaryLayerIDs` accepted lengths 3, 4, and 8;
  length 16 returned `-12900` before the target path.
- `AuxiliaryLayerProperties` returned `-12900`.
- The crafted HEVC decoder vectors (VPS id mismatch, layer-set counts beyond
  the 27.2 bound, and maximum-count stress) all created hardware sessions and
  decoded successfully. The `sub7` vector was rejected by CoreMedia.
- No panic, stale pointer, kernel pointer, kernel read/write, or credential
  mutation was observed.

This closes the remaining public-property route to the AVE validation delta on
this device; the accepted arrays do not reach the unchecked count needed for
the suspected overwrite.

## decmpfs read-side pairing

The repo vectors were pushed to the helper and `chunked-produce0-one` was run
eight times. Each run returned 131072 bytes and some changing kernel-shaped
qwords, but the pulled artifacts had **zero** offsets with the same nonzero
qword in at least six of eight runs. The values are unstable heap/noise data,
not a stable kernel-pointer or arbitrary kernel-read oracle.

## Privilege oracle

The final device check returned:

```text
uid=501(mobile) euid=501(mobile) gid=501(mobile)
setuid(0) -> EPERM
```

No verified kernel read/write primitive or uid-0 transition was obtained in
this continuation.
