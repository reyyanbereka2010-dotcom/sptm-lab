# IPC notification campaign recheck — 2026-11-08

Target: iPhone14,6 / A15 / iOS 27.0.1 / build 24A446.

The previous asynchronous campaign was stopped after inspection found a
worker lock-order deadlock in `JBApp/IpcPortProbe.swift`; it had recorded zero
rounds and was not evidence of a kernel result. The worker now releases the
shared lock before calling `keepNotify`, which also acquires that lock.

The helper was rebuilt, installed, and relaunched successfully. The corrected
campaign was run with `ipclong 2 4000 4`.

Observed log:

```text
round=1..389 success=5397..5400/5400 survived=yes
END rounds=389
```

The helper remained reachable throughout. Final direct identity check:

```text
uid=501(mobile) euid=501(mobile) gid=501(mobile)
(not root — stage C's kernel-write ucred patch has not landed)
```

No kernel panic, reset, helper loss, kernel read/write, credential mutation,
or uid-0 transition was observed. This is a negative result for this bounded
notification stress campaign, not proof that the historical Site-2 hypothesis
is impossible.
