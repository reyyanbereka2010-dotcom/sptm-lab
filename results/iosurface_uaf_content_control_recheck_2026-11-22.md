# IOSurface UAF content-control recheck

Date: 2026-11-22 (local)  
Device: MiPhone, iPhone14,6 / iOS 27.0.1 / `24A446`  
Installed harness: `ReclaimA15`, source SHA `656e7883ad56e7839826a902b2df9c83e40be04dacadf3c9757fdca60466bea6`  
Device action: user-space app launches only. No app install, IPSW flash, restore, or OS update.

## Pattern-filled IOSurface pages

Command:

```text
--mode race-spray --post-spray pat --spray-dur 4
--spray-threads 1 --spray-window 4 --spray-cap 4 --pat-surf 4
--pat 0x4141414141414141 --dur 4 --exit-after 10
```

The console receipt proves that the intended branch ran:

```text
spray start kind=pat dur=4 ... pat=0x4141414141414141
spray ph=pat round=1 held=4 pat=0x4141414141414141
spray ph=pat round=2 held=4 pat=0x4141414141414141
```

The device then rebooted from the known IOSurface null-UAF site. The panic
report is
`results/iosurface_pattern_console_2026-11-22/panics_post/panic-full-2026-11-22-220335.0002.ips`.
It records iOS 27.0.1 (`24A446`), `x0=0`, and `far=0x8`, with
`IOSurface`, `IOGPUFamily`, and `AGXG14P` in the backtrace. The requested
`0x4141414141414141` value did not appear in the dereferenced register.

This is a **clean negative for pattern-controlled `client+0xd8` content** in
this bounded IOSurface-page spray shape. It is not a closure of the
selector-17 UAF or a claim that no other reclaim schedule can control the
field.

## Victim-owned async struct input

The v16 harness fills the kernel-copy input of each async call with a chosen
qword when `--struct-in` is set. The first non-joined run exited before the
post-race oracle window and is retained as inconclusive. The corrected run
held the process for the full window:

```text
--mode race-spray --post-spray none --spray-dur 0
--struct-in 4096 --pat 0x4444444444444444 --exit-after 45
```

The persistent trace is
`results/iosurface_struct_uaf45_console_2026-11-22/appdata/Documents/reclaim.struct-uaf45-20261122.478.ndjson`.
It records:

```text
race done iters=8014 joined=0
@summary
staying alive until t=45 s
exit-after reached                  t=45.284
```

No panic newer than the prior pattern run was present after collection. The
device remained connected. This is a **clean bounded negative for
victim-owned async-input content control** under the full 45-second oracle
window. The marker did not become a kread, kwrite, or arbitrary R/W
primitive.

## v16 kernel-page content sprays

The remaining v16 page-buffer branches were run with the same non-joined
victim shape and console capture.

### Retained IOSurface property data (`osdata`)

Command parameters:

```text
--post-spray osdata --spray-dur 4 --spray-cap 4 --mem-churn 256
--pat 0x4545454545454545 --exit-after 45
```

The console recorded `setv=1`, `churn=256`, four held surfaces, and repeated
`0x4545454545454545` property-page sprays before the device rebooted. The
panic report is
`results/iosurface_osdata_uaf_console_2026-11-22/panics_post/panic-full-2026-11-22-220947.0002.ips`.
It records `x0=0`, `far=0x8`, and the same IOSurface/IOGPU/AGX backtrace.
This is a **clean negative for the bounded retained-property page shape**.

### `setxattr` copyin buffers (`xattr`)

Command parameters:

```text
--post-spray xattr --spray-dur 4 --spray-cap 4
--pat 0x4646464646464646 --exit-after 45
```

The console recorded three rounds of controlled `0x4646464646464646`
attribute buffers before the device rebooted. The panic report is
`results/iosurface_xattr_uaf_console_2026-11-22/panics_post/panic-full-2026-11-22-221147.0002.ips`.
It again records `x0=0`, `far=0x8`, and the same backtrace. This is a
**clean negative for the bounded xattr page-buffer shape**.

### Resident anonymous pages (`mem`)

Command parameters:

```text
--post-spray mem --spray-dur 4 --spray-cap 4
--mem-chunk 1048576 --mem-n 4 --mem-churn 256
--pat 0x4747474747474747 --exit-after 45
```

The console recorded two rounds of four held 1 MiB resident chunks, 4 MiB
held, filled with `0x4747474747474747`, plus the 256-client churn. The panic
report is
`results/iosurface_mem_uaf_console_2026-11-22/panics_post/panic-full-2026-11-22-221335.0002.ips`.
It records `x0=0`, `far=0x8`, and the same IOSurface/IOGPU/AGX backtrace.
This is a **clean negative for the bounded resident-page cross-cache shape**.

## Current primitive grade

The tested content-control hypotheses are closed as clean negatives for the
tested shapes:

1. A pattern-filled IOSurface page did not replace the freed client field.
2. A 4 KiB marker copied by the victim's own async traffic did not produce a
   controlled non-null dereference during the full oracle window.
3. A retained IOSurface property page did not replace the freed client field.
4. A `setxattr` copyin page did not replace the freed client field.
5. A resident anonymous page did not replace the freed client field.

The broader IOSurface selector-17 UAF remains open. The unresolved leads are
the same-zone typed replacement schedules and the prior large 992-client run.
That run remains inconclusive because the connection-cap wait prevented a
valid oracle. No arbitrary kread or kwrite has been demonstrated.

