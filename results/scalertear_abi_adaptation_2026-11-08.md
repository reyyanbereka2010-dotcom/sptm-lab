# Scaler teardown probe ABI adaptation — 24A446

## Change

Updated `JBApp/SSHServer.swift`'s `scalertear` command to match the public
AppleM2ScalerCSCDriver UAF reproduction ABI:

- selector 10 now uses `IOConnectCallMethod` with three scalar inputs and a
  `0x18`-byte structure;
- selector 1 now uses real IOSurface IDs at structure offsets `0x0` and `0x4`,
  with the async flag at `0x8`;
- victim state is set to valid selector-10 state `0`;
- 50 replacement scaler connections are opened and set to valid state `1`;
- replacement connections submit bounded scheduler pressure before cleanup;
- the command remains crash/UAF reachability-only and does not interpret the
  marker as a kernel pointer or attempt a credential change.

The previous probe used `IOConnectCallStructMethod` for selector 10, generic
128-byte Foundation allocations as the spray, and a patterned selector-1
buffer without valid IOSurface IDs. That was not a faithful reproduction of
the public sequence.

## 24A446-specific correction

The local 24A446 selector-10 handler at
`0xfffffff008d035ec` compares the first structure word with `4` and accepts
only values below it. The public `0xDEAD0001` and `0xBEEF0002` markers are
therefore rejected on this build and cannot be used as local reuse markers.
The handler stores the accepted state at client `+0x160` and copies the
remaining 16 bytes to `+0x168`; the probe now uses states `0` and `1` so both
calls reach the state transition.

## Validation

Host-side iPhoneOS build succeeded:

```text
xcodebuild -project SPBYHelper.xcodeproj -scheme SPBYHelper \
  -sdk iphoneos -configuration Debug \
  -destination 'generic/platform=iOS' CODE_SIGNING_ALLOWED=NO build
** BUILD SUCCEEDED **
```

No install or device execution was performed. A successful run would first
establish scaler UAF reachability; it would not, by itself, prove arbitrary
kernel R/W or uid 0.
