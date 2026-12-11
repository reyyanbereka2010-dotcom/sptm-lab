# G12 census-map openability — clean device negative

Date: 2026-11-21

Target: MiPhone, iPhone14,6, iOS 27.0.1, build 24A446.
Helper: com.sptm-lab.SPBYHelper2, uid 501.

## Decisive test

Command: svcscan all

The command ran without a numeric cap. It scanned 1,081 IOService nodes and
312 unique classes, with one open attempt per node. It found 20 openable
classes.

None of the six remaining census-map gap families was openable:

- FairPlayIOKit
- IOAudio2Family
- IOStreamFamily
- AppleMultitouchDriver
- AppleActuatorDriver
- AppleSMC

The classes present in the service plane but not openable do not change this
result. The decisive condition is an openable user-client from the uid-501
helper, and the run found zero of six gap families.

## Post-run oracle

The helper answered both post-run checks:

- id: uid/euid/gid 501/501/501
- krwprep status: target proof CLOSED, kread backend NONE, kwrite backend NONE

The helper remained responsive after the census. No kernel read, kernel write,
credential change, or privilege transition was observed.

## Grade

**CLEAN NEGATIVE for G12 census-map coverage [O].**

This closes only the question “does one of the six uncovered census-map
families expose an app-openable user client on this 24A446 device?” It does not
close the overall kernel read/write objective and does not convert any
incomplete lead into a negative.

## Later investigation

- G3 still needs a 27.3-beta device-side DeviceTree confirmation. MiPhone is
  27.0.1, so this run cannot decide that beta-only question.
- The protocol-aware pkd fuzz branch remains incomplete and is not covered by
  this IOService census.
- No positive kernel read/write primitive has been demonstrated. The standing
  kread and kwrite backends remain NONE.
