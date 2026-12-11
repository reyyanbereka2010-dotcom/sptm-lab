# IOSurface long-dwell candidate replay — clean negative

<!--
[INPUT]: MiPhone iPhone SE (3rd generation), iOS 27.0.1 (24A446), and the
        installed iosurface-reclaim.miphone race-spray harness.
[OUTPUT]: Records one replay of the historical candidate/ambient-broadcast
        cell and its authoritative panic classification.
[POS]: Device evidence for the historical nonzero-dereference branch. The
       historical nonzero samples remain open and are not invalidated by this
       single null-oracle replay.
-->

## Scope

This run replayed the exact long-dwell candidate spray that previously
produced two nonzero dereferences in 18 controlled attempts. The run did not
flash, restore, update, or install iOS.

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
  --tag replay-cand-b0
```

## Observed device evidence

The console recorded the candidate sprayer starting at about 0.058 seconds.
The first 17 victim iterations were visible before CoreDevice lost the remote
process connection. The device rebooted and returned as connected.

The matching crash was copied as:

`panic-full-2026-11-22-224602.0002.ips`

## Panic classification

The panic is the known null-UAF oracle:

- `pc=0xfffffff047ffa014`
- `lr=0xfffffff047a16060`
- `x0=0x0`
- `far=0x8`
- `esr=0x96000005`
- backtrace includes `com.apple.iokit.IOSurface`,
  `com.apple.iokit.IOGPUFamily`, and `com.apple.AGXG14P`

The historical nonzero value was not reproduced. The candidate sprayer did
not have a sustained accumulation window before this fault.

## Verdict

**Clean negative for this replay attempt.** This attempt did not produce a
non-null dereference, a controlled pointer, kread, kwrite, credential
mutation, or UID transition.

The historical nonzero dereference branch remains **OPEN / non-deterministic**
because prior controlled runs recorded `x0 != 0` at the same site. Those values
were user-space pointers and did not establish a kernel write; a future replay
must still distinguish user-space, kernel-space, and null values.

## Evidence

- Panic report: `results/iosurface_replay_cand_b0_2026-11-22/panic-full-2026-11-22-224602.0002.ips`

