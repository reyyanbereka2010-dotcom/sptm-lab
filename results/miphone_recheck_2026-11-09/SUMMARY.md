# MiPhone read-only recheck — 2026-11-09

Device: MiPhone, iPhone14,6, build 24A446 (iOS 27.0.1), USB-attached.
Build: `lab/install_spby.sh` (BUILD SUCCEEDED), launched with `-startHelper` only
(no campaign flags). Checks run over the app's SSH endpoint (`lab/spby_remote.py`)
and `pymobiledevice3 diagnostics ioregistry`. Every check is open/close or a
registry read. Stored 2026-10-26 evidence is unchanged. A note beside it explains the truncation.
Post-rebuild outputs: probe_names_full_after_truncation_fix.txt, probe_post2.txt,
probe_types_post2.txt, install_spby_rebuild2.log.

## Compared with the stored 2026-10-26 results

| Check | Result |
|---|---|
| dart-* nodes in IORegistry | 18, identical set to stored. The device tree has 19; `dart-rsm` is in the tree but not in the registry. |
| probe, default list | AppleT8110DART BadArgument; AGX Unsupported at type 0; AVD NotPrivileged; JPEG and DCP open success. All match stored. |
| probe -types, six shared services | All 8 types identical to stored (T8110DART, AGX, AVD, JPEG, IOMobileFramebuffer, USBHostController). |
| probe -types, USBHostPort and TypeCPort | 8/8 types identical to stored. |

## Corrections found by this recheck

1. **Wrong class names in the stored evidence (false negatives about existence).**
   Stored run reported `AppleANE` and `AppleISP` as "no instance matched". The
   correct classes are `H11ANEIn` and `AppleH13CamIn`. Both exist and reject all
   8 types with Unsupported. Reachability conclusion unchanged.
2. **`AppleUSB20XHCILightningP` (stored line): RESOLVED. It is a display truncation.**
   The stored line is `AppleUSB20XHCILightningPort` cut to 24 characters by the
   probe's `padding(toLength: 24)`. The matched instance was real all along. My
   first rerun copied the truncated string as if it were a class name, so it
   failed to match. Probed by the full name before the fix, it matched (svc
   0x307f) and returned Unsupported on all eight types. The rebuilt app
   (JBApp/SSHServer.swift fix, reinstalled) prints the full name and matches the
   same instance as `AppleT8101USB20XHCILightningPort` (svc 0x790b); both return
   Unsupported (0xe00002c7) on all eight types. The default sweep is unchanged.
3. **Display truncation: FIXED.** The probe printed service names cut to 24
   characters. The match used the full name, so only the display was wrong. The
   width now fits the longest candidate. Confirmed on the device.

## Not run (excluded by decision)

No race, DMA, madvprobe or formation-mode, pref, JPEG selector (s1, s3, s8, s9),
stage C/D/E, kernel-write, decmpfs or AVE campaign was run on the phone. Those
change kernel or driver state and produce exploit primitives. They need a
separately named go-ahead with a stop condition.

## What this recheck does not cover

Campaign-level verdicts (race classification, madvprobe reclaim column, pref tag
counts) were not rerun. The claim "no false negatives or positives" therefore
holds for the reachability, existence and inventory checks above, not for those
verdicts.
