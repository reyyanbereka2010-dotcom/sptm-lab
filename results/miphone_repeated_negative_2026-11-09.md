# MiPhone repeated readiness and driver check

Date: 2026-11-09  
Device: MiPhone, iPhone14,6 / A15, iOS 27.0.1 (24A446)  
App context: `com.sptm-lab.SPBYHelper2`, sandboxed app process

## Repeated readiness checks

Five consecutive rounds ran `id`, `uid0`, and `krwprep status` over the existing
SPBY SSH diagnostic channel. Every round produced the same result:

- real/effective UID remained `501/501` (`mobile`)
- `setuid(0)` returned `-1`, `errno=1 (Operation not permitted)`
- `krwprep` reported `kread backend: NONE` and `kwrite backend: NONE`
- `/var/root` and `/private/var/root` remained denied
- self `vm_read_overwrite` succeeded only for the process's own user address
  space
- the sandbox verdict remained measurement-only; no sandbox bypass was shown

No crash, reboot, credential mutation, or kernel-readback signal occurred.

## Repeated driver reachability checks

Three consecutive rounds opened and closed the matched IOKit services using the
read-only `probe` command:

| Service | Result in all three rounds |
|---|---|
| `AppleM2ScalerCSCDriver` | matched; `open=0x0`, `close=0x0` |
| `AppleH11ANEInterface` | no matching instance |
| `IOMobileFramebuffer` | matched; `open=0x0`, `close=0x0` |
| `IOSurfaceRoot` | matched; `open=0x0`, `close=0x0` |

Opening a user client is only reachability evidence. The runs did not call
fuzzing selectors, trigger a panic path, or claim a read/write primitive.

## Verdict

The repeated device evidence is negative for UID 0, kread, and kwrite. The
scaler, framebuffer, and IOSurface services are reachable from the app, but no
controlled kernel-address read or write was observed. The ANE class was absent
on this device. No install, source change, or destructive device action was
performed for this check.
