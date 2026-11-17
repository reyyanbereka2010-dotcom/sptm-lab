# MiPhone IOSurface campaign — 2026-11-08

Target: iPhone14,6 / A15 / iOS 27.0.1 / build 24A446.

## Notification lifetime probe

```text
iosnotify rounds=256 spray=128 workers=4
set ok=512 err=0 remove ok=256 err=0
stale set-success=256 stale remove-success=256 id-reuse=0
completed without an observed process fault; uid=501
```

The stale registration/removal window is reproducible, but the bounded spray
did not reuse any surface ID or expose a replacement object.

## Lifecycle/selector-17 race

```text
iosclirace churn=4 storm=4 secs=30 sel17=64 delay=0
churn open/close cycles: 2598 (IOServiceOpen errors 0)
sel17 async inserts: 16733 calls, ok=1804 dup=0 err=14929
badArg=8 notReady=0 notOpen=0 other=14921
surface create+drop: 151432
lookups: 7563759 (misses 6496193)
survived: no panic
```

The post-run identity check was:

```text
uid=501(mobile) euid=501(mobile) gid=501(mobile)
setuid(0) -> EPERM
```

No kernel read/write, credential mutation, device reset, or uid-0 transition
was observed. This is a stronger negative device result for the reachable
IOSurface lifetime lead, not proof that the historical race is impossible.
