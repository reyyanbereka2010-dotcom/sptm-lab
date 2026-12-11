# 24A446 syscall-surface R/W oracle recheck

<!--
[INPUT]: uses the already-installed SPBY Helper syscall fuzzer and the
         connected iPhone14,6 running iOS 27.0.1 / build 24A446.
[OUTPUT]: records one bounded all-surface campaign and its kernel-R/W oracle
          result without claiming a primitive from a clean run.
[POS]: dated evidence for the G1 kernel read/write fork and the G14 dynamic
       complement. This file does not close either residual.
-->

## Scope

This was a device-side recheck of the existing installed helper. It did not
install an app, flash firmware, restore the phone, update iOS, or reboot the
device.

| Field | Value |
|---|---|
| Device | iPhone14,6 / iPhone SE (3rd generation) |
| OS | iOS 27.0.1 / 24A446 |
| Bundle | `com.sptm-lab.SPBYHelper2` |
| Process identity | `uid=501`, `euid=501`, `gid=501` |
| Campaign | `ksysfuzz start all 400 4000 0x6b72772d32303236` |
| Surface | BSD syscall, Mach-trap, sysctl/attribute/proc, and opened-fd ioctl corpus |
| Journal | 4,000 valid records; final sequence `3999` |

## Device result

The campaign completed with `running=0`, `calls=4000`, `ok=368`, and
`err=3632`. The error histogram was `EFAULT=1222`, `EINVAL=409`,
`EPERM=497`, `EBADF=912`, and `other=592`.

The explicit corruption or disclosure indicators were all zero:

```text
oob=0
weak_overrun=0
userfault=0
slow_calls=0
watch: pokes=0 armed_seen=0
--- ksysfuzz hits (1 records) ---
```

The one hit-log record is the empty log header. It contains no hit entry.
The newest journal records were syscall numbers 272 and 273 (`sem_trywait`
and `sem_post`). Each had `wrote=0`; the final record used the all-ones
pattern as an argument value and returned no write count or hit marker.

## Classification

**Clean negative for this bounded 4,000-call campaign.** The run produced no
recorded out-of-bounds access, weak overrun, userfault, or watchpoint event.
It also produced no kernel panic and left the phone connected and booted.

This is not a proof that no kernel read/write primitive exists. The helper's
oracle records declared-shape and corruption indicators, not arbitrary
kernel-address readback. It therefore does not close G1 or G14, and it does
not upgrade the standing result:

```text
kread: NONE
kwrite: NONE
uid: 501
```

The remaining open work is the separately named G14 dynamic readback
complement and the IOSurface same-zone replacement branch. Neither was
silently closed by this campaign.

