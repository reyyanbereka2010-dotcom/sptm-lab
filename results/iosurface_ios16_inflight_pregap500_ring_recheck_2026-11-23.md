<!--
[INPUT]: depends on the installed ReclaimA15 harness, MiPhone on iOS 27.0.1
        build 24A446, and the run-local NDJSON receipt pulled over USB.
[OUTPUT]: records the exact 16-client IOSurface same-zone replacement schedule,
          its consumer-side oracle, and its device classification.
[POS]: device receipt for one selector-17 replacement schedule. It does not
       claim arbitrary kernel read or write from a non-triggering schedule.
-->

# IOSurface 16-client in-flight ring recheck — 2026-11-23

## 1. Core implementation

This run tested the selector-17 IOSurface same-zone replacement branch on
MiPhone without changing the installed iOS image. The existing installed
ReclaimA15 harness ran in staged mode with one in-flight replacement window,
500 pre-gap rounds, a 20 ms staged gap, and a 16-client same-type reclaim ring.
The exact launch was:

```text
./devrun.sh ios16_inflight_pregap500_gap20_2026-11-23 80 \
  --mode staged --tag ios16_inflight_pregap500_gap20_2026-11-23 \
  --dur 5 --staged-pregap 500 --staged-gap 0.02 \
  --staged-inflight 1 --broadcast 1 --reclaim 16 --reclaim-ring 16 \
  --reclaim-release-test --reclaim-kind ios --struct-in 24 \
  --pat 0xfffffff000700018 --exit-after 45 --hammer 16 --hammer-win 4
```

The device was reachable and unlocked. The runner used the existing installed
bundle and did not build, sign, install, flash, restore, update, reboot, or
enter recovery mode. The harness source identity in the run receipt is
`ce5e99047a4ca7f5f49ee5f8a157a9f9909646fb3761a998847dfbcce895da85`.

The run-local receipt is the single file
`devruns/ios16_inflight_pregap500_gap20_2026-11-23/Documents/reclaim.ios16_inflight_pregap500_gap20_.12541.ndjson`.
The runner's aggregate analyzer also read 72 historical NDJSON files from the
same Documents directory. Its aggregate counts are not used for this verdict.

The run-local file contains 920 records:

- one `@build` record and one `@summary` record;
- 70 note records;
- 170 close iterations and 170 GPU walks;
- 508 reclaim records, including the 16-client fills and ring-release walks.

Every close iteration reported `ok=1` and `inflight=1`. Every reclaim fill
reported `kind=ios`, `got=16`, and `pool=16`. Every GPU walk and every
ring-release walk reported `st=4`. The run produced no `kptr`, `khit`,
controlled pattern, non-null stale field, or kernel-pointer record. The app
reached its `@summary`, stayed alive to the 45-second exit bound, exited with
`rc=0`, and produced no new panic.

## 2. Taste self-check

This is a clean negative for the exact 16-client staged same-zone schedule.
It is not a clean negative for the broader selector-17 UAF branch because the
run did not prove that every possible replacement timing or allocator layout
was exercised. It is not a kernel read or write positive. The consumer-side
oracle remained the existing status/pointer observation and never reported a
controlled replacement object or an attacker-selected address/value effect.

Evidence:

- [runner log](/path/to/sptm-lab/results/iosurface_reclaim_miphone_2026-11-18/devruns/ios16_inflight_pregap500_gap20_2026-11-23/devrun.log)
- [run-local NDJSON](/path/to/sptm-lab/results/iosurface_reclaim_miphone_2026-11-18/devruns/ios16_inflight_pregap500_gap20_2026-11-23/Documents/reclaim.ios16_inflight_pregap500_gap20_.12541.ndjson)
- [console receipt](/path/to/sptm-lab/results/iosurface_reclaim_miphone_2026-11-18/devruns/ios16_inflight_pregap500_gap20_2026-11-23/console.log)

## 3. Suggestions for improvement

Keep this schedule closed and spend the next escalation effort on the
24A446 IPC request-table consumers. Do not repeat this exact ring unless the
consumer oracle changes or a new allocator/timing variable is introduced.

