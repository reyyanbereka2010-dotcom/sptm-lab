# IOSurface same-type reclaim, eight-client dose below cap — clean negative

<!--
[INPUT]: MiPhone iPhone SE (3rd generation), iOS 27.0.1 (24A446), and the
        installed iosurface-reclaim.miphone staged selector-17 harness.
[OUTPUT]: Records a below-cap high-dose same-type reclaim run and its panic.
[POS]: Device evidence for the same-zone typed replacement branch. The
       saturated no-panic variant remains separately open and inconclusive.
-->

## Scope

This run tested eight held `IOSurfaceRootUserClient` reclaimers per victim
close, with no deferred-free pre-gap and a 20-millisecond staged walk gap. It
was graded before the 512-client harness cap. The run did not flash, restore,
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
  --mode staged --tag ios8-short --dur 1 --staged-pregap 0 \
  --staged-gap 0.02 --staged-inflight 1 --broadcast 1 \
  --reclaim 8 --reclaim-kind ios --hold --hammer 32 --hammer-win 8 \
  --exit-after 12
```

The harness clamps this `--dur 1` invocation to its minimum race budget, so
the console receipt reported `staged start dur=21`. The run still faulted
before the pool could reach its cap.

## Observed device evidence

- The console reached 42 staged rounds.
- Each observed reclaimer fill opened eight same-type clients.
- The last observed fill was `got=8`, `pool=336`.
- The 512-client cap was not reached.
- CoreDevice lost the process connection at about 1.2 seconds.
- The matching panic was copied as
  `panic-full-2026-11-22-224339.0002.ips`.

## Panic classification

The panic is the known null-UAF oracle:

- `pc=0xfffffff0378de014`
- `lr=0xfffffff0372fa060`
- `x0=0x0`
- `far=0x8`
- `esr=0x96000005`
- backtrace includes `com.apple.iokit.IOSurface`,
  `com.apple.iokit.IOGPUFamily`, and `com.apple.AGXG14P`

The eight-client same-type pool therefore did not produce a non-null stale
client value before the faulting walk in this below-cap window.

## Verdict

**Clean negative for the no-pre-gap, 20-millisecond-gap, eight-client schedule
below the pool cap.** No controlled pointer, kread, kwrite, credential
mutation, or UID transition was observed.

The earlier 294-round run that reached `pool=512` and completed without a
panic remains **OPEN / INCONCLUSIVE** because saturation changed the allocation
experiment. The broader same-zone allocator-locality branch remains open.

