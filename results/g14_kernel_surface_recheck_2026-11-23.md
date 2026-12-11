# G14 kernel-surface recheck — bounded syscall and pointer-output negatives

<!--
[INPUT]: depends on the installed SPBYHelper2 `ksysfuzz`, `decmpfs kptrswipe`,
         and `iosleak6` commands, MiPhone iPhone14,6 on iOS 27.0.1 / 24A446,
         and their on-device journals.
[OUTPUT]: records fresh bounded dynamic coverage for syscall, attrlist,
          proc_info, ioctl, Mach-pointer, and IOSurface selector-6 output
          surfaces.
[POS]: device-result note for G14's dynamic complement. It grades the
       observed call/output cells and does not turn bounded leak residue into
       arbitrary kread or kwrite.
-->

Date: 2026-11-23  
Device: MiPhone, iPhone SE (3rd generation), `iPhone14,6`  
OS: iOS 27.0.1, build `24A446`  
UID: `501/501/501`  
Device action: ran the already-installed helper over the existing tunnel. No
app install, IPSW flash, restore, update, reboot, or new iOS image was used.

## Exact commands

```text
ksysfuzz start sysctl 557 240 0x8badf00d
ksysfuzz attr 557 384 0x27112026
ksysfuzz proc 557 384 0x27112027
ksysfuzz ioctl 557 384 0x27112028
decmpfs kptrswipe
iosleak6 128 128
```

Each `ksysfuzz` journal record reported `wrote=0`. The four campaigns
completed their requested call counts and reported zero OOB, weak-overrun, or
userfault hits.

## Observed output

```text
sysctl: calls=240 ok=45 err=195 budget_left=0/240
        EFAULT=0 EINVAL=0 ENOSYS=0 EPERM=55 EBADF=0 EACCES=0 other=140
        oob=0 weak_overrun=0 userfault=0 slow_calls=0

attr:   calls=384 ok=80 err=304 budget_left=0/384
        EFAULT=0 EINVAL=240 ENOSYS=0 EPERM=0 EBADF=0 EACCES=0 other=64
        oob=0 weak_overrun=0 userfault=0 slow_calls=0

proc:   calls=384 ok=46 err=338 budget_left=0/384
        EFAULT=0 EINVAL=46 ENOSYS=0 EPERM=164 EBADF=10 EACCES=0 other=118
        oob=0 weak_overrun=0 userfault=0 slow_calls=0

ioctl:  calls=384 ok=20 err=364 budget_left=0/384
        EFAULT=2 EINVAL=0 ENOSYS=0 EPERM=6 EBADF=0 EACCES=0 other=356
        oob=0 weak_overrun=0 userfault=0 slow_calls=0

decmpfs kptrswipe:
  mach_port_kobject(task_self) kr=0 type=2 addr: 0
  mach_port_kobject(host_priv) kr=0 type=3 addr: 0
  THREAD_IDENTIFIER_INFO: kr=0
  task_info(TASK_BASIC_INFO_64): kr=0 cnt=8
  mach_port_space_basic_info: kr=0
  kptrswipe done: 0 kernel-range hit(s)

iosleak6 128 128:
  kr=0 outSz=3176
  output: 3176 bytes, non-zero u64s=12, kernel-range ptrs=0
  no kernel-range pointers in output
  all non-zero qwords were low/user-looking metadata
```

## Classification

| Surface | Result | Grade |
|---|---|---|
| `sysctl`, `getattrlist`, `proc_info`, and fd `ioctl` write-direction oracle | 1,392 calls completed; all journal records had `wrote=0`; all hit counters were zero. | Clean negative for this bounded write-direction cell. |
| Mach pointer API sweep | 0 kernel-range hits. | Clean negative for this API cell. |
| IOSurface selector 6 output | 3,176 bytes returned, 12 non-zero qwords, 0 kernel-range pointers. | Clean bounded negative for a kernel-pointer leak in this cell. |
| Arbitrary `kread` or `kwrite` | No selected address, controlled value, mutation, or privilege transition. | Not demonstrated; G14 remains open. |

These runs extend the dynamic complement with measured bounded negatives. They
do not close G14: the syscall campaign journals write coverage but does not
classify every returned byte, and the existing decmpfs/`csops` bounded
disclosures remain separate read-side positives. No result here supplies an
address selector or arbitrary value selector for kernel R/W.

