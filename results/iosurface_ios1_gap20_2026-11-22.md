# IOSurface same-type reclaim, one-client dose, no pre-gap — clean negative

<!--
[INPUT]: MiPhone iPhone SE (3rd generation), iOS 27.0.1 (24A446), and the
        installed iosurface-reclaim.miphone staged selector-17 harness.
[OUTPUT]: Records a cap-free same-type reclaim run and its authoritative panic.
[POS]: Device evidence for one timing cell in the unresolved same-zone typed
       replacement branch. It does not close all allocator-locality variants.
-->

## Scope

This run tested one held `IOSurfaceRootUserClient` reclaimer per victim close,
with no deferred-free pre-gap and a 20-millisecond staged walk gap. The pool
remained below the 512-client harness cap. The run did not flash, restore,
update, or install iOS.

Device: MiPhone, iPhone SE (3rd generation), iPhone14,6.

OS: iOS 27.0.1, build 24A446.

Harness: `com.example.iosurface-reclaim.miphone`.

Harness source SHA: `656e7883ad56e7839826a902b2df9c83e40be04dacadf3c9757fdca60466bea6`.

## Command

```text
xcrun devicectl device process launch --console --terminate-existing --timeout 45 \
  --device <DEVICE_UDID_14_6> \
  com.example.iosurface-reclaim.miphone -- \
  --mode staged --tag ios1-gap20 --dur 8 --staged-pregap 0 \
  --staged-gap 0.02 --staged-inflight 1 --broadcast 1 \
  --reclaim 1 --reclaim-kind ios --hold --hammer 16 --hammer-win 1 \
  --exit-after 12
```

## Observed device evidence

The console reached 14 staged rounds before CoreDevice lost the remote process
connection at about 0.38 seconds.

- Every observed round opened one same-type reclaimer (`got=1`).
- The pool reached only `pool=14`; the harness cap was not reached.
- The controlled GPU walk reported `st=4` for the observed rounds.
- The matching system crash was copied as
  `panic-full-2026-11-22-224113.000.ips`.

## Panic classification

The panic is the known null-UAF oracle:

- `pc=0xfffffff046822014`
- `lr=0xfffffff04623e060`
- `x0=0x0`
- `far=0x8`
- `esr=0x96000005`
- backtrace includes `com.apple.iokit.IOSurface`,
  `com.apple.iokit.IOGPUFamily`, and `com.apple.AGXG14P`

Because the run stayed below the reclaimer cap, the result is not explained
by later saturation. The held one-client reclaimer did not produce a non-null
stale-client value in this timing cell.

## Verdict

**Clean negative for the no-pre-gap, 20-millisecond-gap, one-client schedule.**
It produced no controlled pointer, kread, kwrite, credential mutation, or UID
transition.

The broader selector-17 same-zone branch remains open for other allocator
locality and per-CPU free-list schedules.

## Evidence

- Panic report: `results/iosurface_ios1_gap20_2026-11-22/panic-full-2026-11-22-224113.000.ips`

