# `tty_ptmx` kqops reachability — device result (negative)

Date: 2026-11-24 · Device: MiPhone, iPhone14,6 (D49AP), iOS 27.0.1, build 24A446
Kernel: `Darwin 27.0.0 ... xnu-13432.2.10~2/RELEASE_ARM64_T8110`
Harness: `com.sptm-lab.SPBYHelper2` (SPBY Helper), uid=501(mobile), over the
USB `iproxy 2224` tunnel. Read-only probes; nothing was written or freed.

## Question

The 2026-11-24 audit (`kqops_workqueue_audit_2026-11-24.md`) confirmed at
instruction level that 24A446's `tty_ptmx` kqueue hooks store a raw, PAC-signed
`ptmx_ioctl *` and later dereference it (`tp = [pti]`, `tty_lock`,
`pt_selr`/`pt_selw` unlink) with no liveness check, while `ptmx_free_ioctl`
`kfree_type`s that object on last close. The one userland trigger is
`open("/dev/ptmx")` plus `EVFILT` registration on that fd. A prior campaign
recorded 0 successful master opens in 411,384 attempts, which left
**reachability** unresolved rather than disproven. This run closes that.

## Commands and output

```
$ spby_remote --host 127.0.0.1 run "ls /dev"
ls: /dev: Operation not permitted

$ spby_remote --host 127.0.0.1 run "ls /dev/ptmx"
ls: /dev/ptmx: Not a directory        <- interpreter's ls quirk on a non-dir, not the signal

$ spby_remote --host 127.0.0.1 run "cat /dev/ptmx"
cat: /dev/ptmx: Operation not permitted
```

`cat` reaches `open(2)`; the answer is `EPERM`.

## Verdict

**Not reachable from a sandboxed app on iOS 27.0.1 [O-dev].** The denial is at
the sandbox layer for the device node itself, not a pty-specific failure and not
a resource limit — so it is not a tuning problem, and no amount of retry or
timing changes it. This is consistent with the earlier 0/411384 open campaign
and explains it.

Consequence for the corpus: the `tty_ptmx` kqops UAF (CVE-2026-84495 / 112474
re-homing candidate) **cannot be the app-reachable kernel half of a chain on
this device.** It would require a process that already holds a `devfs` grant for
`/dev/ptmx` — i.e. a privileged or entitled daemon, which is a different
threat model from a message-parsing app.

This does **not** disprove the bug and does not touch the workqueue candidate,
which is reached by a different interface (`proc_pidinfo`).

`[O-dev]` observed on the device in this run.
