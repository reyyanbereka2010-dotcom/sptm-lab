# AppleM2Scaler non-null property path — bounded device negative

Date: 2026-11-21

Target: MiPhone, iPhone14,6, iOS 27.0.1, build 24A446.
Helper: com.sptm-lab.SPBYHelper2, uid 501.

## Run

Command: scalerprops

The helper created the source and destination IOSurfaces successfully. The
accepted property cases returned success and left the destination canary
unchanged:

- nil-properties: success, 0/16,384 canary bytes changed
- dither-0: success, 0/16,384 changed
- dither-3: success, 0/16,384 changed
- hist-bins-8: success, 0/16,384 changed

The invalid or oversized property cases returned kIOReturnBadArgument and
left the full destination canary intact:

- dither-4
- hist-bins-9
- comm-type3-zero
- comm-type3-max
- comm-five-entries

## Grade

**CLEAN NEGATIVE for this bounded scaler property/canary path [O].**

The run observed no userspace destination corruption and no nonstandard return
for an accepted case. The command's oracle is a userspace canary only; this is
not proof that all scaler selectors are safe and is not a kernel-memory claim.
The helper remained uid 501. No kernel read/write primitive was demonstrated.
