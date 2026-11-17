# IOSurface notification/UAF recheck — 2026-11-08

Device: iPhone14,6 / A15 / iOS 27.0.1 / 24A446. Helper identity: uid 501.

## External-repository notification probe

Command:

```text
iosnotify rounds=128 spray=128 workers=4
```

Observed:

```text
set ok=256 err=0 remove ok=128 err=0
stale set-success=128 stale remove-success=128 id-reuse=0
completed without an observed process fault; uid=501
```

Every round accepted the initial registration and, after the surface was
released while its ID remained live, accepted a subsequent registration and
removed the stale entry. This reproduces the 24A446 lifetime window described
by the external repository; it does not by itself expose the freed object or
provide a write.

## IOSurfaceRoot lifecycle/selector race

Command:

```text
iosclirace churn=2 storm=4 secs=12 sel17=1 delay=1
```

Observed:

```text
churn open/close cycles: 511  (IOServiceOpen errors 0)
sel17 async inserts: 680 calls, ok=345 dup=0 err=335
rc histogram: badArg(0xe00002c2)=1 notReady(0xe00002d8)=0 notOpen(0xe00002bc)=0 other=334
surface create+drop: 177796
lookups: 3073108  (misses 1632122)
survived: no panic. The race did not fire in this window;
```

The absent `0xe00002d8` guard is consistent with 24A446. The process and device
survived; no kernel read/write, credential mutation, or uid transition was
observed. Existing static analysis shows the freed user-client and notify node
are type-segregated allocations, so these runs do not supply a controllable
replacement object.
