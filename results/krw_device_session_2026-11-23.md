# MiPhone kernel R/W device session — bounded diagnostics

<!--
[INPUT]: depends on the already-installed SPBYHelper2 diagnostic helper,
         MiPhone iPhone14,6 on iOS 27.0.1 / 24A446, the USB iproxy tunnel,
         and the existing krwprep and ksysfuzz command paths.
[OUTPUT]: records the exact device-side commands, receipts, and R/W boundary
          from this session without treating unstable disclosure as kread.
[POS]: current device receipt for the kern-rw continuation. It separates
       helper reachability, bounded disclosure, race survival, and arbitrary
       kernel read/write primitives.
-->

Date: 2026-11-23  
Device: MiPhone, iPhone SE (3rd generation), `iPhone14,6`  
OS: iOS 27.0.1, build `24A446`  
Bundle: `com.sptm-lab.SPBYHelper2`  
UID: `501/501/501`  
Transport: USB `iproxy` `2224:2224` to `127.0.0.1:2224`  

## Device boundary

The existing installed helper was launched with CoreDevice using `--no-activate`
and `-startHelper`. The USB tunnel was then opened with:

```text
iproxy -u <DEVICE_UDID_14_6> 2224:2224
```

The session did not install an app or an iOS image. It did not flash, restore,
update, reboot, or enter recovery mode.

The identity round-trip was:

```text
[spby] /bin/sh unavailable (posix_spawn EPERM) — built-in interpreter active
uid=501(mobile) euid=501(mobile) gid=501(mobile)
(not root — stage C's kernel-write ucred patch has not landed)
```

## Commands and receipts

### Descriptor inventory

Command:

```text
ksysfuzz fdprobe
```

Receipt:

```text
ksysfuzz fdprobe: 13 descriptors
ioctl descriptors: 13
  fd=19  sock:inet:stream
  fd=20  sock:inet:dgram
  fd=21  sock:inet6:stream
  fd=22  sock:inet6:dgram
  fd=23  sock:unix:stream
  fd=24  sock:unix:dgram
  fd=25  sock:route:raw
  fd=26  sock:system:ctl
  fd=27  /dev/null
  fd=18  /dev/zero
  fd=28  /dev/random
  fd=29  /dev/urandom
  fd=31  /dev/aes_0
```

This is an inventory result. It does not identify a kernel pointer or a
caller-controlled copy destination.

### Read/write readiness

Command:

```text
krwprep status
```

Receipt:

```text
target proof: CLOSED until a controlled address change is observed
kread backend: NONE
kwrite backend: NONE
sandbox: uid=501 euid=501 gid=501
sandbox: self vm_read_overwrite kr=0x0 bytes=16
sandbox verdict: measurement only; no sandbox bypass
```

The installed helper therefore has no claimed arbitrary-read or arbitrary-write
backend in this device cell.

### Bounded disclosure repeat

Command:

```text
krwprep leak 3
```

Receipt:

```text
leak: decmpfs xattr gate=passed
=== decmpfs repeat start (x3) ===
r1 chunked-produce0-one: stat=131072 read=131072B other=5866 small-int=97 user-range=1262 zero=9159
r2 chunked-produce0-one: stat=131072 read=131072B other=3349 small-int=1247 user-range=493 zero=11295
r3 chunked-produce0-one: stat=131072 read=131072B other=2217 small-int=9 user-range=32 zero=14126
=== decmpfs repeat end ===
leak samples=3 kernel-shaped-qwords=5 stable-same-offset=0
leak verdict: unstable/absent; kread gate remains CLOSED
```

Classification: clean positive for the existing bounded disclosure behavior;
clean negative for a stable address oracle in this three-sample run; clean
negative for arbitrary `kread64` and `kwrite32/64` in this device cell.

### Bounded IPC stress

Command:

```text
krwprep race ipc 30 4
```

Receipt:

```text
race mode: bounded notification stress (use 'ipc1' for targeted producer race)
ipcfuzz — ipc_port request-table notify stress (112507 / Site-2)
ops=20000 threads=4 — bounded, not a write PoC
sequential DEAD_NAME: live=256/256
replace-storm rounds=1152 on 24 ports
destroy-race pool=48 ports
race: joined (10s cap)
kern_return histogram (21488 calls):
  kr=0 (KERN_SUCCESS) count=21485
  kr=0xf (KERN_INVALID_NAME) count=3
KERN_SUCCESS=21485/21488
survived=yes  (process still here — no kernel abort observed)
note: a hit would be a kernel panic/abort, not a userspace kr [I]
race verdict: survival or KERN_SUCCESS is not kread/kwrite
```

Classification: clean negative for a crash or an observable R/W primitive in
this bounded notification-stress schedule. Survival is not evidence of a
kernel write.

### `aa3a238` exact-entry device schedule

Host mapping:

```text
bsd_syscall_table[386].sy_call = 0xfffffff00aa3a4b0
aa3a4b0 -> aa3a104 -> copyout 0xfffffff00aa3a238
```

Command:

```text
ksysfuzz one 386 128 24a446386
```

Receipts:

```text
running=0 mode=one:386 seq=128
current: phase=6 number=386(__mac_get_proc) pattern=127
calls=128 ok=0 err=128 budget_left=0/128
errno: EFAULT=95 EINVAL=33 ENOSYS=0 EPERM=0 EBADF=0 EACCES=0 other=0
oob=0 weak_overrun=0 userfault=0 slow_calls=0
```

The journal contained 128 valid records. The newest records remained on
syscall 386, with `decl=0` and `wrote=0`. The helper stayed alive and the hit
log contained no records.

Classification: clean device negative for a canary overrun, a returned
copyout anomaly, a crash, or an observable arbitrary R/W effect in this exact
entry schedule. This does not close `aa3a238`: all calls returned before a
successful provider result was observed, so the indirect callback contract
still requires host-side proof or a more direct, valid-input device harness.

### USB recheck after the exact-entry schedule

The same already-installed helper was queried again over the same USB tunnel.
No app or iOS image was installed, and the phone was not flashed, restored,
updated, rebooted, or moved into recovery.

`krwprep leak 3` returned three 131072-byte buffers with
`kernel-shaped-qwords=28` and `stable-same-offset=0`; the verdict remained
`unstable/absent; kread gate remains CLOSED`.

`krwprep race ipc 30 4` completed 21488 calls: 21482 `KERN_SUCCESS` and six
`KERN_INVALID_NAME`, with the process surviving and no kernel abort. The
result remains a clean negative for an observable arbitrary R/W primitive in
that bounded schedule.

## Verdict

This is a complete device-side diagnostic session for the currently installed
helper. It confirms:

- the phone stayed on iOS 27.0.1 / 24A446;
- the helper ran as uid 501 and no stage-C credential patch was active;
- the decmpfs disclosure remained unstable, with zero stable same-offset
  samples;
- the bounded IPC race survived without a kernel abort;
- the fresh USB recheck again produced unstable disclosure only and survived
  the bounded IPC stress without a kernel abort;
- the exact syscall-table entry that reaches `aa3a238` completed 128 calls
  without an OOB, overrun, fault, or R/W oracle;
- no arbitrary kernel read or write was demonstrated.

The static G5 copyout rows `a420e3c` and `a6fd334`, together with the
remaining allocator-provenance census, were not directly mapped to a helper
command by this session. The device receipts above must not be used to close
those static leads. The separate host callback-contract recheck closes
`aa3a238` as bounded label serialization; that closure is not based on the
device schedule.

