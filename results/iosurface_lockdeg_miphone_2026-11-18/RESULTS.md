# README lock-worker trigger on MiPhone — 2026-11-18

## Target and harness

- Device: MiPhone, `iPhone14,6` (A15), iOS `27.0.1` build `24A446`.
- Isolated app bundle: `com.example.iosurface-lockdeg.miphone`.
- Source: `main.m`, dedicated replay of only the README `lockdeg` sequence; the recovered campaign runner and its shared bundle ID were not used.
- Run directory: `run-20261118-092448/`.
- Source SHA-256: `28d6b41218ced0d415e6bcc0cf9b2b99248cf79abc05cd1f647ba86abf2ccdb8`.
- Built executable SHA-256: `68473c2bbf96403463931b77daa265fefb67f5c71e8b37e98ab6bdeb77af5231`.
- Captured NDJSON SHA-256: `948051e1f9e44c96d86c8365f9844cae0f35c8f94bc89fc05d38c6ea9b360fae`.

## Trigger fidelity

Each of 100 iterations did the sequence in isolation:

1. Open IOSurfaceRoot and call selector 17 using `IOConnectCallAsyncMethod`, a single nonzero reference (`0x1122334455667788`), and a 24-byte structure input `{1,2,3}`.
2. Create a 64×4 BGRA surface.
3. Start four workers continuously calling `IOSurfaceLock` / `IOSurfaceUnlock`.
4. Wait `200 + (iter % 40) * 25` microseconds; close the connection while workers are active.
5. Wait 300 microseconds, stop/join workers, then release the surface.

The async wake receive right remained allocated across the iterations and was released after the campaign. No other selector variants, surface churn, GPU work, or other leads were run.

## Observed result

- Build, codesign verification, install, and launch succeeded.
- All 100 selector-17 calls returned `KERN_SUCCESS`.
- 100/100 cases have both `begin` and `end` records; no dangling case and no harness error.
- The informational `@trigger` note says `iterations: 1` (a stale label); the executable plan,
  100 distinct case keys, and final `ran=100, ends=100` summary establish the actual count.
- Per-iteration lock/unlock counts ranged from 354 to 2,671.
- The app completed the full loop in approximately 0.15 seconds of harness time.
- The pre-run and post-run `systemCrashLogs` snapshots contain the same sole panic report, `panic-full-2026-11-17-072702.0002.ips`; no new `panic-full` appeared.
- The device remained available after the run.

## Interpretation

The README lock-worker trigger **did not reproduce a panic on MiPhone in this 100-iteration run**. That is a clean negative for this specific run and hardware/software combination, not proof that the sequence can never trigger or that the historic panic had this cause. The recovered repository itself later retracts attribution of that historic panic to `lockdeg`; this run does not change that correction. No controlled reclaim was attempted, and kernel read/write capability remains unresolved.

The device's relevant A15 oracle remains the previously analyzed null-lock `Kernel data abort` at static `0xa24a014`, `far=0x8`; no new panic occurred to classify against it.
