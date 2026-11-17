# CVE-2026-84495 device session summary (20261110_213436)

Full log: `results/run_84495_20261110_213436.log`

Probes: `dnnotify 180 8`, `iokmap 5 2`
Panic pulls: `results/panic_pulls_84495_20261110_213436/`

**HIT84495: no** — no panic in a candidate range from this session.

A clean session means the probes did not reach the bug this time; it does
not prove the bug is absent. Increase `DNN_SECS`/`IOK_SECS`/`*_THREADS` and repeat.
