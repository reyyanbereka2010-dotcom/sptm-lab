# IOSurface long-dwell candidate replay, second sample — clean negative

<!--
[INPUT]: MiPhone iPhone SE (3rd generation), iOS 27.0.1 (24A446), and the
        installed iosurface-reclaim.miphone race-spray harness.
[OUTPUT]: Records a second replay of the historical candidate/ambient-broadcast
        cell and its authoritative panic classification.
[POS]: Device evidence for the historical nonzero-dereference branch. The
       older nonzero samples remain open and are not closed by this null run.
-->

## Scope

This run repeated the same long-dwell candidate spray as the prior replay. It
did not flash, restore, update, or install iOS.

Device: MiPhone, iPhone SE (3rd generation), iPhone14,6.

OS: iOS 27.0.1, build 24A446.

Harness: `com.example.iosurface-reclaim.miphone`.

Harness source SHA: `656e7883ad56e7839826a902b2df9c83e40be04dacadf3c9757fdca60466bea6`.

## Command

```text
xcrun devicectl device process launch --console --terminate-existing --timeout 700 \
  --device <DEVICE_UDID_14_6> \
  com.example.iosurface-reclaim.miphone -- \
  --mode race-spray --post-spray cand --broadcast 0 \
  --rate-us 150 --spray-dur 540 --dur 545 --exit-after 600 \
  --tag replay-cand-b0-2
```

## Observed device evidence

The console recorded the candidate sprayer starting at about 0.042 seconds.
The first spray receipt showed `opened=2`, `pool=2`; the victim then reached
44 visible iterations before CoreDevice lost the remote process connection.
The device rebooted and returned as connected.

The matching crash was copied as:

`panic-full-2026-11-22-224806.000.ips`

## Panic classification

The panic is the known null-UAF oracle:

- `pc=0xfffffff03728a014`
- `lr=0xfffffff036ca6060`
- `x0=0x0`
- `far=0x8`
- `esr=0x96000005`
- backtrace includes `com.apple.iokit.IOSurface`,
  `com.apple.iokit.IOGPUFamily`, and `com.apple.AGXG14P`

No nonzero stale-client value was observed in this replay.

## Verdict

**Clean negative for replay attempt two.** It produced no controlled pointer,
kread, kwrite, credential mutation, or UID transition.

The older historical nonzero dereferences remain **OPEN / non-deterministic**.
Those values were user-space pointers and did not establish a kernel write; a
future positive would still need a kernel-space `x0` or a surviving L1 oracle.

## Evidence

- Panic report: `results/iosurface_replay_cand_b0_2_2026-11-22/panic-full-2026-11-22-224806.000.ips`

