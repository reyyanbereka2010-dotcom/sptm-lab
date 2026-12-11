# README lock-worker trigger on MiPhone — fidelity-corrected replay

**Run:** 2026-11-18, `run-v2-20261118-093449/`  
**Target:** MiPhone, iPhone14,6 (A15), iOS 27.0.1 build 24A446.

## Revision

This is a separately named revision of the first MiPhone replay. The previous
`main.m` and `RESULTS.md` are preserved unchanged. `main.v2.m` corrects the
wake-port lifetime: it allocates a fresh receive right before each lockdeg
iteration and drops it after the workers and surface are cleaned up, matching
the recovered `main.panic.m` sequence. The v2 app uses bundle identifier
`com.example.iosurface-lockdeg.miphone.v2`, so it has a fresh app-data container
and cannot skip the earlier run's completed case keys.

## Artifacts

- Source: `main.v2.m`
- Runner: `run-v2.sh`
- Output: `run-v2-20261118-093449/`
- Source SHA-256: `6288995c571dab6a3336d96244d9cab3c36fafb3f60b090ed3911240ba8e87ff`
- Built executable SHA-256 (pre-sign, as logged by the runner):
  `4e9465b33592c133adf68f8e42c44510606546931de803670dd7ee76c4cf1bef`
- Captured NDJSON SHA-256: `4faf248ed5d95480d9d2e33913ff4a4d8bca446aeed442a4ba0c1b1d8611eca7`

## Observed result

- Build and strict code-signature verification succeeded; app install and launch
  succeeded on the identified target.
- The executable ran 100/100 planned iterations: 100 distinct case keys, each
  with both `begin` and `end`; no iteration was skipped or marked with a harness
  error.
- All 100 asynchronous selector-17 calls returned `KERN_SUCCESS`.
- Four iterations reported zero lock/unlock loop iterations; the other 96
  reported 210–2,327 calls. Thus the run completed, but the lock-worker overlap
  was not demonstrated in those four iterations.
- Pre- and post-run `systemCrashLogs` snapshots both listed only
  `panic-full-2026-11-17-072702.0002.ips`; `new-panics.txt` is empty. The device
  remained available after execution.

## Interpretation

The README lock-worker sequence did **not** reproduce a new panic in this
100-iteration MiPhone run, including the corrected per-iteration wake-port
lifetime. This is a negative for this bounded run and target, not a proof that
the sequence can never panic. There was no new panic to classify against the
A15 null-lock oracle (`0xa24a014`, `far=0x8`). No controlled reclaim was shown;
this result does not establish or refute kernel read/write capability. The
historic panic attribution remains withdrawn per the IOSurface correction
record.

## Validation

- `plutil -lint Info.v2.plist entitlements.v2.plist`: passed.
- `bash -n run-v2.sh`: passed.
- NDJSON parse/count: 100 complete cases, 100 successful selector-17 calls,
  zero harness errors.
- Panic snapshot comparison: no new panic report.
