# Kernel pointer and mapping surfaces — clean negative (2026-11-21)

Target: MiPhone, iPhone14,6, iOS 27.0.1, build 24A446.
Helper: `com.sptm-lab.SPBYHelper2`, uid 501.

## Runs

The device-side checks ran after the fresh syscall battery and decmpfs
rechecks:

```text
decmpfs kptrswipe
decmpfs mapmem
iomap IOSurfaceRoot 0 15 0
krwprep status
```

`kptrswipe` returned no kernel-range values. The task, thread, port-space,
and sysctl observations contained no value in the configured kernel range;
the two `mach_port_kobject` calls returned zero addresses.

`mapmem` attempted types 0 through 15 on the bounded service set
`IOSurfaceRoot`, `AGXAccelerator`, `IOMobileFramebuffer`, and
`AppleJPEGDriver`. Every map attempt returned `0xe00002c2` and no mapping
was read.

The direct `iomap IOSurfaceRoot 0 15 0` control also returned
`0xe00002c2` for every type. No user mapping, kernel-range value, or
post-close fault appeared, and the helper stayed responsive.

Post-run readiness remained:

```text
uid=501 euid=501 gid=501
target proof: CLOSED
kread backend: NONE
kwrite backend: NONE
```

## Grade

**CLEAN NEGATIVE — bounded kernel-pointer and IOConnectMapMemory64 surfaces.**
The tested app-facing mapping paths did not return a mapped region or a
kernel-range pointer. This does not decide the separate G14 stack-copyout
read complement, and it does not establish arbitrary kernel read/write.
