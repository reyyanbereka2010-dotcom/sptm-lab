# IOSurface staged reclaim with deferred-free pre-gap — clean bounded negative

<!--
[INPUT]: MiPhone iPhone SE (3rd generation), iOS 27.0.1 (24A446), and the
        existing iosurface-reclaim.miphone staged selector-17 harness.
[OUTPUT]: Records one no-flash device run and its authoritative panic oracle.
[POS]: Device evidence for the IOSurface selector-17 lifetime branch. This
       report grades only this schedule and does not close the broader
       same-zone replacement investigation.
-->

## Scope

This run tested whether a deferred-free pre-gap lets a same-size IOSurface
reclaimer occupy the freed selector-17 client before the in-flight callback
dereferences it. The run did not flash, restore, update, or install iOS.

Device: MiPhone, iPhone SE (3rd generation), iPhone14,6.

OS: iOS 27.0.1, build 24A446.

Harness: `com.example.iosurface-reclaim.miphone`.

Harness source SHA: `656e7883ad56e7839826a902b2df9c83e40be04dacadf3c9757fdca60466bea6`.

## Command

```text
xcrun devicectl device process launch --console --terminate-existing --timeout 60 \
  --device <DEVICE_UDID_14_6> \
  com.example.iosurface-reclaim.miphone -- \
  --mode staged --tag pregap1 --dur 8 --staged-pregap 1000 \
  --staged-gap 0.1 --staged-inflight 1 --broadcast 1 \
  --reclaim 1 --reclaim-kind ios --hold --hammer 16 --hammer-win 1 \
  --exit-after 35
```

The relevant schedule was:

1. Start selector-17 spam against the victim.
2. Close the victim while one callback remained in flight.
3. Wait 1000 microseconds before opening the same-kind reclaimer.
4. Hold the reclaimer and run 16 hammer threads with a one-client window.

## Observed device evidence

The console reached at least 50 staged close/reclaim rounds before the device
control channel was invalidated.

- First round: `sent=211`, `ok=1`, `fail=210`, `close_us=126`.
- First reclaimer: `got=1`, `pool=1`.
- Round 50: `sent=146`, `ok=1`, `fail=145`, `close_us=20`.
- Round 50 reclaimer fill: `got=1`, `pool=50`.
- The console reported `gpu st=4` throughout the observed fill.
- The device channel failed at about 5.35 seconds, before normal campaign
  completion.

CoreDevice then reported MiPhone as temporarily unavailable and the device
returned as connected. The matching system crash was copied from
`systemCrashLogs`:

`panic-full-2026-11-22-223154.ips`

## Panic classification

The panic is an authoritative kernel data abort from the known null-UAF path:

- `pc=0xfffffff04281e014`
- `lr=0xfffffff04223a060`
- `x0=0x0`
- `far=0x8`
- `esr=0x96000005`
- backtrace includes `com.apple.iokit.IOSurface`,
  `com.apple.iokit.IOGPUFamily`, and `com.apple.AGXG14P`

The `x0=0` and `far=0x8` pair shows that this run did not produce a non-null
reclaimed object at the dereference site. The reboot therefore confirms the
existing bounded denial-of-service oracle, not a controlled pointer, kernel
read, or kernel write.

## Verdict

**Clean negative for this schedule.** The 1000-microsecond deferred-free
pre-gap, one same-kind IOSurface reclaimer, held-client pool, and 16-thread
hammer did not establish same-zone replacement or an arbitrary kernel R/W
primitive.

The broader IOSurface selector-17 same-zone replacement branch remains open.
This report does not close cross-type replacement, allocator-locality, or
non-null callback-control leads.

## Evidence

- Panic report: `results/iosurface_pregap1_reclaim_2026-11-22/panic-full-2026-11-22-223154.ips`
- Device build and harness source were observed during launch.

