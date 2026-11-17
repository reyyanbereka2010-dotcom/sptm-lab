# IPC request-table race — longer live attempt

Date: 2026-11-08  
Device: iPhone14,6 / A15 t8110 / iOS 27.0.1 / 24A446

The repository's corrected request-table race harness was started as:

```text
ipc1race 120 6
```

The host-side SSH wrapper timed out before the harness returned its final
counters. This is an execution-timeout result, not a kernel-fault oracle.
Immediately afterward, the helper was reachable and reported:

```text
uid=501(mobile) euid=501(mobile) gid=501(mobile)
```

No panic, device reset, helper loss, privileged return, kernel read/write, or
credential mutation was observed. The longer attempt is therefore
**inconclusive**; the earlier completed 30-second crossing campaign remains
the bounded negative result for this race configuration.
