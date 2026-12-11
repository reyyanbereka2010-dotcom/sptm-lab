# G7 selector-17 foreground-toggle recheck — later investigation (2026-11-21)

Target: MiPhone, iPhone14,6, iOS 27.0.1, build 24A446.
Helper: `com.sptm-lab.SPBYHelper2`, uid 501.

## Run

The existing observer ran five times with:

```text
ios17observe surfaces=256 wait=1000
```

During each one-second post-close wait, the signed app
`com.sptm-lab.worsequery` was launched with `devicectl`. Each launch returned
success, so the helper was backgrounded by a real foreground-app transition.
Every observer run returned:

```text
selector17 async=0x00000000 close=0x00000000
surfaces created+dropped=256 post-close messages=0
```

The helper stayed responsive and remained uid/euid/gid `501/501/501`.

## Grade

**LATER INVESTIGATION — no post-close message observed under this trigger.**

This is stronger reachability evidence than a standalone bounded wait, but it
is not promoted to a clean negative because the observer itself treats a
bounded no-message window as inconclusive and does not prove that the kernel
queued no stale notification outside the one-second receive window. No kernel
read/write or process fault was observed.
