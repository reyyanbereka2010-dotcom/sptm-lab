# IPC1 race harness fix and recheck — MiPhone / 24A446

## Defect found

The first fresh short run, `ipc1race 5 2`, terminated the helper with a
Swift `EXC_BREAKPOINT`/`SIGTRAP`. The device crash report identified the
fault as `IpcRace1.run`, while a worker was still in `mach_port_allocate`.
The cause was the unconditional construction of `3..<nthreads` when the
public command accepted `nthreads == 2`; Swift traps when a `Range` lower
bound exceeds its upper bound. This was a harness bug, not a kernel panic.

## Fix

`JBApp/IpcRace1.swift` now creates the extra-worker range only when
`nthreads > 3`. The two-worker configuration still runs the grow and
SEND_NOTIFY workers and no longer forms an invalid range.

## Verification

- `git diff --check`: passed.
- `xcodebuild -project SPBYHelper.xcodeproj -scheme SPBYHelper -sdk iphoneos
  -configuration Debug -derivedDataPath /tmp/spby-ipc-fix-build
  CODE_SIGNING_ALLOWED=NO build`: passed.
- Signed device build installed and launched on MiPhone.
- `ipc1race 2 2` completed without helper loss:
  - 44 entry-table growth windows;
  - 2,133,857 successful notification calls;
  - 3,742 SEND_NOTIFY rounds, all `0x10000004`;
  - no kernel abort observed;
  - post-run identity remained `uid=501`.

## Boundary

This is a valid negative for the corrected two-worker harness configuration.
It does not prove that the A446 IPC request-table defect is unreachable for
all schedules, and it does not provide a kernel read/write primitive.
