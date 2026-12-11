# IOSurface inflight-0 same-zone recheck — clean negative

<!--
[INPUT]: depends on the installed `ReclaimA15` v16 harness, the iOS 27.0.1 /
24A446 MiPhone state, and matched staged runs with and without same-type
reclaimers.
[OUTPUT]: records whether the selector-17 notify path survives when all async
workers stop before `IOServiceClose`, with a bounded same-zone ring as the
replacement attempt.
[POS]: device-result record for the IOSurface 112477 lifetime branch. It closes
only the inflight-0 schedule and leaves the known in-flight UAF branch open.
-->

Date: 2026-11-23  
Device: MiPhone, iPhone SE (3rd generation), `iPhone14,6`  
OS: iOS 27.0.1, build `24A446`  
Harness: `com.example.iosurface-reclaim.miphone`  
Harness source: `main.reclaim.v16.m`, SHA-256
`ce5e99047a4ca7f5f49ee5f8a157a9f9909646fb3761a998847dfbcce895da85`  
Device action: launched the already-installed test app only. No app install,
IPSW flash, restore, update, or new iOS image.

## Question

The known IOSurface 112477 oracle is normally created by stopping the async
workers only after the victim connection is closed. This pair tests the
opposite ordering: stop and join all selector-17 workers first, then close the
victim. The second run adds eight same-type `IOSurfaceRootUserClient`
reclaimers, rotates them through a bounded ring, and performs a walk after each
ring drain. The no-reclaimer run is the matched control.

## Runs

### Control: no reclaimer

```text
--mode staged --tag inflight0_control_2026-11-23 --dur 4
--staged-pregap 0 --staged-gap 0.02 --staged-inflight 0
--broadcast 1 --exit-after 15
```

Receipt:

```text
staged start dur=4 gap=0.020s inflight=0 broadcast=1 reclaimRing=0
staged done rounds=138
exit-after reached
```

The run produced 138 close/gpu pairs, all with `st=4`, reached `@summary`,
and created no new panic report.

### Same-type ring: eight reclaimers

```text
--mode staged --tag inflight0_ring8_2026-11-23 --dur 4
--staged-pregap 0 --staged-gap 0.02 --staged-inflight 0
--broadcast 1 --reclaim 8 --reclaim-ring 8
--reclaim-release-test --reclaim-kind ios
--exit-after 30 --hammer 16 --hammer-win 8
```

Receipt:

```text
staged start dur=4 gap=0.020s inflight=0 broadcast=1 reclaimRing=8
staged done rounds=141
exit-after reached
```

The persistent trace records 141 close/gpu pairs. Every fill opened
`got=8,pool=8`. Every controlled walk and every `ring-release-walk` returned
`st=4`. The trace reached `@summary` and `exit-after`; the runner found no new
panic report.

## Verdict

**Clean negative for the inflight-0 teardown schedule.** With all async
selector-17 workers stopped before `IOServiceClose`, neither the matched
control nor the eight-client same-type ring produced the null-UAF panic, a
non-null reclaimed client value, a controlled `client+0xd8` value, a kernel
pointer, a read primitive, a write primitive, a KASLR leak, or a privilege
transition.

This result narrows the device trigger: the tested notify consumer did not
produce an oracle when the victim was closed after the async workers had
stopped. It does not prove that teardown is safe, and it does not close the
in-flight shape where the known null-UAF oracle occurs. The remaining same-zone
question is whether a reclaimer can control the freed client during that
in-flight window; the tested ring did not answer that question.

## Evidence

- Control trace:
  `results/iosurface_reclaim_miphone_2026-11-18/devruns/inflight0_control_2026-11-23/reclaim.inflight0_control_2026-11-23.583.ndjson`
- Same-type trace:
  `results/iosurface_reclaim_miphone_2026-11-18/devruns/inflight0_ring8_2026-11-23/reclaim.inflight0_ring8_2026-11-23.582.ndjson`
- Control runner log:
  `results/iosurface_reclaim_miphone_2026-11-18/devruns/inflight0_control_2026-11-23/devrun.log`
- Same-type runner log:
  `results/iosurface_reclaim_miphone_2026-11-18/devruns/inflight0_ring8_2026-11-23/devrun.log`

