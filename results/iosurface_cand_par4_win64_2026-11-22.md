# IOSurface parallel candidate spray with rolling window — clean negative

<!--
[INPUT]: MiPhone iPhone SE (3rd generation), iOS 27.0.1 (24A446), and the
        installed iosurface-reclaim.miphone race-spray harness.
[OUTPUT]: Records a bounded parallel candidate-spray attempt and its panic.
[POS]: Device evidence for the candidate allocator-locality branch. It does
       not close the historical nonzero observation from older boots.
-->

## Scope

This run used four concurrent candidate sprayers and a 64-client rolling
window. Candidate spray was silent with respect to the harness's own GPU walk,
so the first walk could occur after candidate allocation. The run did not
flash, restore, update, or install iOS.

Device: MiPhone, iPhone SE (3rd generation), iPhone14,6.

OS: iOS 27.0.1, build 24A446.

Harness: `com.example.iosurface-reclaim.miphone`.

Harness source SHA: `656e7883ad56e7839826a902b2df9c83e40be04dacadf3c9757fdca60466bea6`.

## Command

```text
xcrun devicectl device process launch --console --terminate-existing --timeout 90 \
  --device <DEVICE_UDID_14_6> \
  com.example.iosurface-reclaim.miphone -- \
  --mode race-spray --post-spray cand --broadcast 0 \
  --rate-us 150 --spray-dur 30 --dur 35 --exit-after 45 \
  --spray-threads 4 --spray-window 64 --spray-cap 256 \
  --tag cand-par4-win64
```

## Observed device evidence

The console receipt showed four candidate sprayer threads starting at about
0.050–0.056 seconds. The victim reached 15 visible iterations before
CoreDevice lost the remote process connection.

The matching crash was copied as:

`panic-full-2026-11-22-225010.0002.ips`

## Panic classification

The panic is the known null-UAF oracle:

- `pc=0xfffffff049432014`
- `lr=0xfffffff048e4e060`
- `x0=0x0`
- `far=0x8`
- `esr=0x96000005`
- backtrace includes `com.apple.iokit.IOSurface`,
  `com.apple.iokit.IOGPUFamily`, and `com.apple.AGXG14P`

No nonzero stale-client value, kernel pointer, controlled pointer, kread, or
kwrite was observed.

## Verdict

**Clean negative for the four-thread, 64-client rolling-window candidate spray.**

The older nonzero dereference samples remain **OPEN / non-deterministic** as a
historical UAF observation. They were user-space values and did not establish
a kernel write. This current bounded variation did not reproduce them.

