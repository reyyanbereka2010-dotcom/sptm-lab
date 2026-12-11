# G7 current-source observer harness recheck — 2026-11-21

## Scope

The installed Nov-09 helper did not contain `ios17observe`, so a disposable
minimal current-source observer was built to run the selector-17 lifecycle
oracle with a 10-second Mach receive timeout. It used the exact MiPhone
target: iPhone14,6, iOS 27.0.1, build 24A446.

## Harness result

The minimal observer compiled and was signed with the existing development
identity. The first UIKit delegate-entry variant exited with code 0 but did
not create its Documents result or emit the oracle output. The explicit
`UIApplicationMain` variant was then run with `devicectl --console`; it
terminated with **signal 5** before producing the result. During both attempts,
`worsequery` was launched after 0.8 seconds to force a foreground transition.

No `selector17` return code, close code, message count, or crash-side kernel
observation was obtained. The signal is therefore a harness failure, not a
kernel negative or positive. The known helper was restored afterward and
`krwprep status` again reported target proof `CLOSED`, kread `NONE`, kwrite
`NONE`, and uid/euid/gid `501/501/501`.

## Grade

**Later investigation.** The existing five-run helper observer result remains
inconclusive. This retry does not change that grade; a stable observer harness
is still required before G7 can receive a clean negative or positive.
