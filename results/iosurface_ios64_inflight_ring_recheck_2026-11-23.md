# IOSurface 64-client in-flight same-zone ring — clean negative (2026-11-23)

<!--
[INPUT]: depends on the run-local `ios64_inflight_gap20_2026-11-23` console,
        NDJSON, panic snapshot, the already-installed ReclaimA15 v16 harness,
        and MiPhone running iOS 27.0.1 / 24A446.
[OUTPUT]: records whether a 64-client same-type IOSurface ring replaces the
          freed client during the selector-17 in-flight window.
[POS]: device-result note for the IOSurface lifetime branch. It closes only
       this 64-client schedule and does not claim arbitrary kernel R/W.
-->

Date: 2026-11-23

Device: MiPhone, iPhone SE (3rd generation), `iPhone14,6`

OS: iOS 27.0.1, build `24A446`

Harness: `com.example.iosurface-reclaim.miphone`, ReclaimA15 v16
Device action: launched the already-installed harness only. No app install,
IPSW flash, restore, update, reboot, or recovery transition was requested by
this run.

## Question

The 32-client in-flight ring completed without a replacement signal. This run
increased the same-type `IOSurfaceRootUserClient` reclaimer ring to 64 while
keeping the selector-17 worker in flight during victim close.

## Exact run

```text
./results/iosurface_reclaim_miphone_2026-11-18/devrun.sh \
  ios64_inflight_gap20_2026-11-23 65 \
  --mode staged --tag ios64_inflight_gap20_2026-11-23 \
  --dur 4 --staged-pregap 1000 --staged-gap 0.02 \
  --staged-inflight 1 --broadcast 1 \
  --reclaim 64 --reclaim-ring 64 --reclaim-release-test \
  --reclaim-kind ios --struct-in 24 --exit-after 50
```

The runner verified that the device was reachable and unlocked before launch.
The installed bundle identity remained `com.example.iosurface-reclaim.miphone`.

## Run-local evidence

The run-specific NDJSON file contains 603 valid JSON records:

```text
reclaim.ios64_inflight_gap20_2026-11-23.642.ndjson
```

The run achieved:

| Observation | Result |
|---|---:|
| Victim rounds / closes | 106 |
| Victim selector-17 successful submissions | 106 total, one per round |
| Reclaimer fills | 106 |
| Reclaimer count per fill | `got=64,pool=64` in all 106 fills |
| Controlled GPU walks | 106, all `st=4` |
| Release-test walks after draining the prior ring | 105, all `st=4` |
| New panic reports | 0 |
| Console result | `rc=0` |
| Exit condition | bounded `exit-after reached` at approximately 50 seconds |

The console also records `stagedInflight=1`, `stagedPreGap=1000`,
`staged-gap=0.020s`, `reclaimN=64`, `reclaimRing=64`, and
`reclaimKind=ios`. Every reclaimer set was opened after the victim close and
held through its controlled walk. The next round drained the prior set and
the release-test walk completed before the next victim was created.

## Classification

| Lead | Result | Grade |
|---|---|---|
| 64-client same-type replacement | No replacement signal in 106 rounds. | **Clean negative for this schedule.** |
| Controlled pattern reaching `client+0xd8` | The fixed 24-byte input shape was supplied, but no controlled pattern was observed in the dereference. | **Clean negative for this schedule.** |
| Non-null stale `client+0xd8` dereference | No non-null fault or kernel-valued replacement was observed. All controlled walks completed with `st=4`. | **Clean negative for this schedule.** |
| Kernel pointer disclosure | None observed in the run-local panic or console evidence. | **Clean negative for this schedule.** |
| Arbitrary `kread` or `kwrite` | No selected address, selected value, mutation, or privilege transition appeared. | **Not demonstrated.** |
| Harness survival | The run reached summary and the bounded exit normally. | **Clean positive for the survival oracle.** |

This result closes only the tested 64-client ring with the listed timing and
release-test sequence. It does not close the selector-17 UAF, prove that all
same-zone allocator schedules fail, or convert the known null-UAF denial of
service into a general negative for kernel R/W.

## Evidence paths

- Console: `/path/to/sptm-lab/results/iosurface_reclaim_miphone_2026-11-18/devruns/ios64_inflight_gap20_2026-11-23/console.log`
- Run trace: `/path/to/sptm-lab/results/iosurface_reclaim_miphone_2026-11-18/devruns/ios64_inflight_gap20_2026-11-23/reclaim.ios64_inflight_gap20_2026-11-23.642.ndjson`
- Panic diff: `/path/to/sptm-lab/results/iosurface_reclaim_miphone_2026-11-18/devruns/ios64_inflight_gap20_2026-11-23/panics_new.txt`
- Runner log: `/path/to/sptm-lab/results/iosurface_reclaim_miphone_2026-11-18/devruns/ios64_inflight_gap20_2026-11-23/devrun.log`

