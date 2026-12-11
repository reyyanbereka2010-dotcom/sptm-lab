# IOSurface lifetime leads — independent kernel-R/W recheck

Date: 2026-11-22 (local)  
Device: MiPhone, iPhone14,6 / iOS 27.0.1 / `24A446`  
Run identity: uid 501, `com.sptm-lab.SPBYHelper2`, refreshed helper build

## Why this run is separate from `krwprep`

The readiness command is a bookkeeping gate. Its `kread backend: NONE` and
`kwrite backend: NONE` lines do not prove that no kernel read or write exists.
This recheck therefore exercises the IOSurface lifetime candidates directly
and scores the kernel-facing observations separately from the helper banner.

## Private-notify replacement matrix

Command:

```text
iosnotify rounds=256 spray=128 workers=4 spraynotify
```

Observed:

```text
rounds=256 spray=128 workers=4 uid=501
set ok=512 err=0 remove ok=256 err=0
stale set-success=256 stale remove-success=256 id-reuse=0
completed without an observed process fault; uid=501
```

The run kept the stale surface identifier live, raced four workers through the
private set/remove notification path, and allocated 128 same-path IOSurface
objects per round. It produced no non-null replacement oracle, no reported
kernel pointer, no controllable writeback, no process fault, and no UID change.

This is a **clean bounded negative for this private-notify matrix**. It is not
a closure of the selector-17 client UAF: the harness does not expose the freed
`IOSurfaceRootUserClient` slot or prove that the sprayed objects occupy that
same kernel zone.

## Public lifetime race

Command:

```text
iosrace 8 30
```

Observed:

```text
created+dropped: 861689
lookups: 10431768  (misses 4523438)
survived: no panic. The race did not fire in this window.
```

Misses are expected after teardown. The process stayed alive. This is a
bounded negative for the tested create/drop-versus-lookup schedule, not proof
that the lifetime race is absent.

## Post-close observer

Command:

```text
ios17observe surfaces=256 wait=1000
```

Observed:

```text
selector17 async=0x00000000 close=0x00000000
surfaces created+dropped=256 post-close messages=0
oracle: INCONCLUSIVE_NO_POST_CLOSE_MESSAGE
```

The observer explicitly refuses to call a bounded zero-message window a
negative. No kernel address or value interpretation was performed.

## Primitive grade

No independent kread or kwrite primitive was demonstrated in these three
matrices. The result is not a claim that no primitive exists. The remaining
decisive step is a verified same-zone replacement of the freed
`IOSurfaceRootUserClient` allocation, followed by a consumer-side oracle that
distinguishes a reclaimed controlled object from the current null UAF fault.

Receipts are preserved in the command output and the adjacent G7/G14 reports.

## Same-type reclaim attempts

The separate `com.example.iosurface-spray.miphone` harness was rebuilt from
`main.spray.v2.m` with source SHA
`4eb6a360a61563e0be284ff3822ac4ab4337661bea9ff67e472e81717a5179bd` and
installed on MiPhone. These runs were scored from the device panic reports and
process state. The harness labels were not used as proof.

### Staged victim without replacement spray

Command:

```text
--mode staged --dur 12 --staged-gap 0.1 --staged-inflight 1
--broadcast 1 --exit-after 35
```

The first victim close logged 815 selector-17 calls, one success, and 814
failures. The host console then lost its remote process connection and the
device rebooted. The pulled panic report
`results/iosurface_spray_miphone_2026-11-19/device_pull_20261122/panic-full-2026-11-22-194518.000.ips`
contains `x0=0`, `far=0x8`, and IOSurface/IOGPU/AGX in the backtrace. This is
the known null-UAF baseline, not evidence of replacement.

### Small same-type replacement spray

Command:

```text
--mode race-spray --post-spray ios --spray-dur 0.5 --hold
--quiet-us 20000 --rate-us 10000 --batch 8 --exit-after 40
```

The sprayer held 144 live `IOSurfaceRootUserClient` connections. The victim
completed 20 close iterations, each with one successful selector-17 call. The
device then rebooted. The pulled report
`results/iosurface_spray_miphone_2026-11-19/device_pull_20261122/panic-full-2026-11-22-195328.000.ips`
again contains `x0=0`, `far=0x8`, and the same IOSurface/IOGPU/AGX site. This
is a clean bounded negative for this 144-client timing and spray shape: it did
not produce a non-null reclaimed `client+0xd8` oracle. It does not prove that
all same-zone reclaim schedules fail.

### Large spray remains inconclusive

A faster run held 992 live clients, after which the victim's next
`IOServiceOpen` blocked and the sprayer stopped advancing. The process stayed
alive until it was terminated. No new panic was created. Because the result
is explained by the IOSurface connection-cap/resource-wait confound, it is
not a positive or a clean negative for reclaim.

## Independent read-side check

The refreshed helper returned 20 actual `read()` buffers of 131072 bytes for
`decmpfs repeat 20 chunked-produce0-one`. Three raw buffers were pulled from
the device into
`results/decmpfs_raw_recheck_2026-11-22/`. Pairwise byte differences were
23423, 15597, and 30369. Direct `xxd` inspection found kernel-shaped values,
including `+0xaf90 = 0xffffffffffffffff` in one sample, a repeated
`0xfffffffffffffdfc` run at `+0x8000` in another, and pointer-shaped values
at unrelated offsets in the third. The data is real returned kernel-heap
residue, but the offsets and values are not stable. This independently
confirms a bounded read-side disclosure; it does not provide arbitrary
address selection or a kread64 primitive.

The IOSurface read-shaped checks were also run directly. `iosleak6 128 128`
returned 3176 bytes with 12 non-zero qwords and zero kernel-range pointers.
`ios34` returned `0xe00002bf` with no output. Neither produced a selectable
kernel address.

## Current grade

The evidence now separates three claims:

1. The readiness banner is not proof of absence.
2. A bounded kernel-heap disclosure is independently real on 24A446.
3. This IOSurface selector-17 UAF still has no independently demonstrated
   arbitrary kread or kwrite. The same-zone replacement branch remains open
   only as an unresolved schedule/allocator question, with the 992-client
   run explicitly retained as inconclusive.
