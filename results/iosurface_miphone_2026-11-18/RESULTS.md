# MiPhone IOSurface UAF harness run — 2026-11-18

## Target and build

- Device: MiPhone, `iPhone14,6` (A15), iOS `27.0.1` build `24A446`.
- Bundle: `com.example.iosurface112477.miphone` (isolated from the recovered runner's bundle ID).
- Source: `main.m`, copied from the recovered IOSurface harness and narrowed to the measured
  `sel17 → sel18(sync) → sel17 → IOServiceClose → final IOSurface release` sequence.
- Run output: `run-20261118-091318/`.
- Source SHA-256 embedded in the app's startup record:
  `0fde7a7644eec81582e130499fa94b9f7e67ac407599c9fa7c0d5684a73565ac`.
- Pre-sign executable SHA-256 printed by the runner: `c7507b59152c799c29b54970b0203b91fe0387631c7871757f99727202393355`.
- Signed executable SHA-256 at final artifact inspection:
  `7b32a33aa6a9a2298bb8328c4ffca05e329e13382661729e5f28438379b7d7a6`.
- Captured NDJSON SHA-256:
  `235cf6253adf311daeb09648d1a65e3ad85986c8dab5043580e3dae43db0b15d`.

## Observed result

- Build, codesign verification, install, and launch succeeded.
- Calibration: synchronous selector 17 returned `kIOReturnBadArgument`; asynchronous selector 17
  shapes 1–3 succeeded; selector 18 calibration's generic shape was rejected, while the actual
  sequence's synchronous selector 18 call succeeded in every iteration.
- 20/20 cases have both `begin` and `end` records.
- `sel17_first`, `sel18_sync`, and `sel17_reinsert`: `SUCCESS` in all 20 cases.
- IOSurface creation and `IOSurfaceLookup` both succeeded in all 20 cases; both releases and
  client close were recorded in every case.
- Run summary: `ran=20`, `ends=20`, `skips=0`, no dangling case; elapsed harness time ~4.64 s.
- Surface IDs observed: 117 once, then 12 for the remaining cases (normal ID reuse; not treated
  as a UAF signal).
- After the runner retrieved the completed run, a separate diagnostic `devicectl --console`
  launch read the same app container and appended a second startup/calibration/summary set with
  `ran=0, skips=20`; it did not rerun the 20 cases. The raw NDJSON is retained as captured, and
  the run counts above refer only to the first `ran=20, ends=20, skips=0` summary.
- No new `panic-full` report appeared in the post-run `systemCrashLogs` listing. The only
  `panic-full` entry remained the previously collected Nov 17 report. The post-run snapshot and
  the Nov 17 report are not copied into this result directory.

## Excluded engineering failures

Before the scene-compatible build, the initial app shell terminated in UIKit's
`UIApplicationEvaluateRuntimeIssueForNoSceneLifecycleAdoption` check. The three
`IOSurfaceProbe-2026-11-18-091144/091233/091246.ips` reports are user-process `EXC_BREAKPOINT`
launch failures, not kernel panics and not IOSurface test results; copies are kept in
`panics_pre/`. The minimal `SceneDelegate`/scene manifest was added before the successful run.

## Interpretation boundary

This is a clean MiPhone result for this one sequence and this 20-iteration window. It does not
identify the historical trigger or explain the Nov 17 A15 null-lock panic. No `lockdeg`,
`postclose`, fuzz, or other lead was run here.
