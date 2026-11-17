# IOSurface lifecycle UAF recheck — 24A446

Date: 2026-11-08
Target: iPhone14,6 / A15 / iOS 27.0.1 / build 24A446

Command:

```
iosclirace churn=4 storm=4 secs=20 sel17=64 delay=0
```

Observed:

```
open/close cycles: 1639, IOServiceOpen errors: 0
sel17 async inserts: 786, ok=199, err=587
badArg=1, notReady=0, notOpen=0, other=586
surface create+drop: 120501
lookups: 6882683, misses=6283666
no panic; device survived
```

The run again reached the selector-17 gate and exercised the 24A446 teardown
window, but it produced no observable stale-object effect. `notReady=0` is
consistent with the absent 27.2 guard; it is not evidence that the stale node
was later consumed. A follow-up identity check remained
`uid=501 euid=501 gid=501`; `tryroot` still returned EPERM for all three setuid
variants and for root-only file and task-port probes.

Result: the IOSurface UAF remains reachable but unweaponised. No kernel R/W,
credential mutation, panic, or uid-0 transition was observed.
