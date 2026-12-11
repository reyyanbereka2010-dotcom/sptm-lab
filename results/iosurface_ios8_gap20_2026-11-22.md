# IOSurface same-type reclaim, eight-client dose, no pre-gap — inconclusive

<!--
[INPUT]: MiPhone iPhone SE (3rd generation), iOS 27.0.1 (24A446), and the
        installed iosurface-reclaim.miphone staged selector-17 harness.
[OUTPUT]: Records a completed same-type reclaim run whose no-panic result is
        confounded by the harness client cap.
[POS]: Device evidence for the unresolved same-zone typed-replacement branch.
       This report intentionally leaves the branch open.
-->

## Scope

This run tested eight held `IOSurfaceRootUserClient` reclaimers per victim
close, with no deferred-free pre-gap and a 20-millisecond staged walk gap. The
run did not flash, restore, update, or install iOS.

Device: MiPhone, iPhone SE (3rd generation), iPhone14,6.

OS: iOS 27.0.1, build 24A446.

Harness: `com.example.iosurface-reclaim.miphone`.

Harness source SHA: `656e7883ad56e7839826a902b2df9c83e40be04dacadf3c9757fdca60466bea6`.

## Command

```text
xcrun devicectl device process launch --console --terminate-existing --timeout 45 \
  --device <DEVICE_UDID_14_6> \
  com.example.iosurface-reclaim.miphone -- \
  --mode staged --tag ios8-gap20 --dur 8 --staged-pregap 0 \
  --staged-gap 0.02 --staged-inflight 1 --broadcast 1 \
  --reclaim 8 --reclaim-kind ios --hold --hammer 32 --hammer-win 8 \
  --exit-after 12
```

## Observed device evidence

The app completed normally with exit code 0.

- Controlled staged rounds: `294`.
- First observed round: `got=8`, `pool=8`, GPU status `4`.
- The first 64 rounds accumulated eight held same-type clients each,
  reaching `pool=512`.
- Rounds after the 512-client cap reported `got=0`, while the existing pool
  remained held.
- The app reached `@summary` and `exit-after reached` at about 12.24 seconds.
- No new panic was created during the run, and the device stayed connected.

## Classification

This is **inconclusive**, not a clean positive or clean negative.

The no-panic result is compatible with a live same-zone reclaimer occupying
the stale slot, which would be the desired L1 condition. It is also compatible
with the resource-cap confound: after `pool=512`, no new reclaimer allocation
could occur, and the victim's later `got=0` behavior no longer samples the
intended allocation race. The run does not expose the stale `client+0xd8`
value directly, so it cannot distinguish these explanations.

## Verdict

**OPEN / INCONCLUSIVE.** The eight-client, zero-pre-gap, 20-millisecond-gap
cell did not produce a kernel panic or a kernel R/W primitive. The same-zone
replacement branch remains open for a cap-free or bounded-pool schedule that
preserves new victim opens and proves which object occupies the freed slot.

No kread, kwrite, credential mutation, or UID transition was observed.

