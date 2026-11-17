# H1 dnnotify campaign summary (20261110_220120)

Log: `results/h1_campaign_20261110_220120.log`
Probe: `dnnotify 75 4` x 4 rounds (bounded; relaunch on degraded round)

**H1 destroy-with-requests cycles this campaign: 8551247**
New panic reports pulled: 0 (`/path/to/sptm-lab/results/panic_pulls_h1_20261110_220120`)

**HIT84495: no** — no panic in an H1/H2 candidate range from this campaign.

A clean campaign means the race window was not hit; it does not prove the
bug is absent. See `docs/DEVICE_TEST_84495.md` §1 for the evidence bar.
