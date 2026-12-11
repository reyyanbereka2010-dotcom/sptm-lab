# Kernel-entry dynamic battery — clean write-direction negative (2026-11-21)

Target: MiPhone, iPhone14,6, iOS 27.0.1, build 24A446.
Helper: `com.sptm-lab.SPBYHelper2`, uid 501.

## Run

The device campaign ran with:

```text
ksysfuzz all 557 0 20261121
```

The command completed all six whole-mode phases: BSD syscall sweep, sysctl,
attrlist, proc-info, Mach-trap, and per-file-descriptor ioctl. The run reached
sequence 30,965 and completed with:

```text
running=0 mode=all seq=30965
calls=30965 ok=2502 err=28463
oob=0 weak_overrun=0 userfault=0 slow_calls=0
```

The hit file contained no records. The newest journal records were the final
ioctl batch, with the guard reports showing `wrote=0` for each record. The
helper stayed responsive after the campaign.

Post-run identity and readiness checks remained:

```text
uid=501 euid=501 gid=501
target proof: CLOSED
kread backend: NONE
kwrite backend: NONE
```

## Grade

**CLEAN NEGATIVE — bounded write-direction battery.** No tested syscall,
sysctl, attrlist, proc-info, Mach-trap, or reachable ioctl shape changed the
guarded bytes outside the declared output region, and the campaign did not
panic or establish a kernel read/write backend.

This result does not close G14. `ksysfuzz` records overrun/write guards, not
the complete contents of every stack-backed `copyout` source. The G14 device
read complement remains later investigation because the decmpfs inputs still
returned zero bytes and therefore supplied no buffer for `leak_classify.py`.

