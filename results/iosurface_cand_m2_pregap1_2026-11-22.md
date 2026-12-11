# IOSurface staged reclaim with AppleM2Scaler candidate — clean bounded negative

<!--
[INPUT]: MiPhone iPhone SE (3rd generation), iOS 27.0.1 (24A446), and the
        installed iosurface-reclaim.miphone staged harness.
[OUTPUT]: Records a filtered cross-type reclaim run and its panic classification.
[POS]: Device evidence for the IOSurface selector-17 cross-type replacement
       branch. It does not close the broader allocator or page-reuse leads.
-->

## Scope

This run tested a filtered off-type 0x148 reclaimer. The reclaimer opened
`AppleM2ScalerCSCDriver` clients after each victim close and held them across
the controlled IOSurface walk. The run did not flash, restore, update, or
install iOS.

Device: MiPhone, iPhone SE (3rd generation), iPhone14,6.

OS: iOS 27.0.1, build 24A446.

Harness: `com.example.iosurface-reclaim.miphone`.

Harness source SHA: `656e7883ad56e7839826a902b2df9c83e40be04dacadf3c9757fdca60466bea6`.

## Command

```text
xcrun devicectl device process launch --console --terminate-existing --timeout 45 \
  --device <DEVICE_UDID_14_6> \
  com.example.iosurface-reclaim.miphone -- \
  --mode staged --tag cand-m2-pregap1 --dur 8 \
  --staged-pregap 1000 --staged-gap 0.1 --staged-inflight 1 \
  --broadcast 1 --reclaim 1 --reclaim-kind cand \
  --reclaim-class M2Scaler --hold --hammer 16 --hammer-win 1 \
  --exit-after 12
```

## Observed device evidence

The console reached 32 controlled rounds before CoreDevice lost the remote
process connection at about 3.65 seconds.

- The harness opened one candidate reclaimer per round.
- Every observed reclaimer line reported
  `cls=AppleM2ScalerCSCDriver`.
- The first round reported `got=1`, `pool=1`.
- Round 32 reported `got=1`, `pool=32`.
- The controlled GPU walk reported `st=4` in the observed rounds.

The matching system crash was copied from `systemCrashLogs`:

`panic-full-2026-11-22-223718.000.ips`

## Panic classification

The panic matches the known null-UAF oracle:

- `pc=0xfffffff03fabe014`
- `lr=0xfffffff03f4da060`
- `x0=0x0`
- `far=0x8`
- `esr=0x96000005`
- backtrace includes `com.apple.iokit.IOSurface`,
  `com.apple.iokit.IOGPUFamily`, and `com.apple.AGXG14P`

The candidate reclaimer therefore did not place a non-null object at the
stale client slot before the faulting walk. No controlled pointer, kread, or
kwrite was demonstrated.

## Verdict

**Clean negative for the filtered AppleM2Scaler schedule.** The 1000-microsecond
pre-gap, 100-millisecond staged gap, one held M2Scaler reclaimer, and 16-thread
hammer did not establish cross-type replacement.

The broader page-reuse and same-zone allocator-locality branches remain open.

## Evidence

- Panic report: `results/iosurface_cand_m2_pregap1_2026-11-22/panic-full-2026-11-22-223718.000.ips`
- The launch console recorded the exact candidate class for each observed
  reclaimer allocation.

