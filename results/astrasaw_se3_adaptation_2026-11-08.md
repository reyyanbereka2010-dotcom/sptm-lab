# AstraSaw SE 3 adaptation — 2026-11-08

Target: MiPhone, iPhone14,6 / A15 / t8110 / iOS 27.0.1 / 24A446.

## Changes

- Ported the scaler probe to the t8110 selector shapes used by the SE 3:
  selector 1 with a 0x1b0 structure, selector 10 with a 0x18 structure,
  and selector 11 as a bounded 0x298-byte state copy-out.
- Removed the A17 scalar-call fallbacks from the scaler calibration path.
- Added address-dependent kernel-header validation before any scaler output can
  be treated as a kernel read.
- Recognized iPhone14,6/A15/t8110 in the device gate and updated the run banner.
- Kept the AVE2 and Scaler paths fail-closed: surviving input and changed
  user-visible output do not set `kreadWorks` or `kwriteWorks`.
- Corrected the summary primitive label so an unsuccessful AVE2 probe reports
  `none` instead of `AVE2-DPB`.

## Build validation

`MIN_IOS=17.0 ./scripts/build-device.sh` completed successfully. The output is
an unsigned arm64 IPA with a valid `Info.plist`; only existing Swift warnings
were emitted. IPA SHA-256:

`b281a4e0d4dbbadb60dc1b4f6603f55cd5703724d3edc2ccb545a976da8485b7`

## Result boundary

No live install or launch was performed. The 24A446 evidence still shows no
address-dependent kernel read, kernel write, credential mutation, or uid-0
transition. The IOSurface F1OOB geometry is accepted on this build, but its
AGX resource span equals the allocation and does not provide a cross-object or
kernel write.
