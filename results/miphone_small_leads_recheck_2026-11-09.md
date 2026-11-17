# MiPhone smallest-leads recheck — 2026-11-09

Target: iPhone14,6 / A15 / iOS 27.0.1 / build 24A446, SPBYHelper2, uid 501.

## AppleAVE2 auxiliary-array boundary

Command: `ave hevc-props`

- `HEVCAuxiliaryIDs` and `HEVCAuxiliaryLayerIDs` accepted lengths 3, 4, and 8;
  setter, copy-back, prepare, and encode all returned success.
- Length 16 was rejected by the VideoToolbox property boundary with
  `-12900`; the copied count was zero and the encode still completed without
  reaching the candidate array path.
- `AuxiliaryLayerProperties` was rejected with `-12900`.

Verdict: the observed app-to-VideoToolbox-to-AppleAVE2 path remains bounded.
No out-of-bounds signal, kernel read/write, panic, or credential change was
observed.

## decmpfs repeat

Command: `decmpfs repeat 3 chunked-produce0-one`

- All three reads returned the promised 131072 bytes.
- Two runs were mostly zero-filled; one run contained a small non-zero residue.
- `decmpfs leak-summary` classified the residue as unstable kernel-shaped or
  other data. The positions and values varied between runs; no stable text or
  data pointer was established.

Verdict: the previously established uninitialized/stale-memory disclosure is
still reproducible, but this recheck does not upgrade it to an arbitrary
kernel-read or KASLR primitive. It remains read-only and supplies no write
control.

## Post-run health and privilege check

- `selftest`: 14/14 passed.
- `krwprep status`: target proof CLOSED; kread backend NONE; kwrite backend
  NONE.
- `id`: uid/euid/gid 501/501/501.
- `uid0`: `setuid(0)` rejected with `EPERM`.

No device reset, helper loss, or privilege transition occurred.

## Indexed-store census cross-check

The corrected host census over `results/kctriage_all_24A446.json` returned four
rows: three duplicate representations of the same AppleH11ANEInterface
selector-1 handler and one AppleFirmwareKit selector-1 handler. The ANE rows
are already registration-gated on this device. The AppleFirmwareKit handler is
the previously identified caller-sized copy candidate, not a newly discovered
primitive.

Device check: `probe AFKSharedMemoryRegion` returned `svc=0 (no instance
matched)`. The AFK service is absent from the A15 registry, so the static
AppleFirmwareKit shape has no live reachability on MiPhone.

The separate `openable_idxstore.py --kext AppleFirmwareKit` result of zero is
not a missed hit: that tool intentionally filters to the device's openable-kext
set, which excludes AFK. The whole-triage `handler_scan.py` result above is the
tool that surfaced the static AFK row.
