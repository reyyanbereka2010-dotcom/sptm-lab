# AppleAVE2 bounded HEVC-property device recheck — 2026-11-10

Target: MiPhone, iPhone14,6 / A15, iOS 27.0.1 (24A446), SPBY helper uid 501.

## Bounded command

```text
id
ave hevc-props
```

The probe creates ordinary hardware HEVC sessions, sets only small auxiliary
array lengths, submits one normal NV12 frame per session, and invalidates the
session. It does not use the known AVE panic-band temporal-layer values, heap
sprays, races, malformed bitstreams, or kernel-state mutation.

## Receipt

```text
uid=501(mobile) euid=501(mobile) gid=501(mobile)

AVE HEVC length=3 [HEVCAuxiliaryIDs] set=0 copy=0 count=3
AVE HEVC length=3 [HEVCAuxiliaryLayerIDs] set=0 copy=0 count=3
AVE HEVC length=3 encode: prepare=0 pixel=0 encode=0
AVE HEVC length=4 [HEVCAuxiliaryIDs] set=0 copy=0 count=4
AVE HEVC length=4 [HEVCAuxiliaryLayerIDs] set=0 copy=0 count=4
AVE HEVC length=4 encode: prepare=0 pixel=0 encode=0
AVE HEVC length=8 [HEVCAuxiliaryIDs] set=0 copy=0 count=8
AVE HEVC length=8 [HEVCAuxiliaryLayerIDs] set=0 copy=0 count=8
AVE HEVC length=8 encode: prepare=0 pixel=0 encode=0
AVE HEVC length=16 [HEVCAuxiliaryIDs] set=-12900 copy=0 count=0
AVE HEVC length=16 [HEVCAuxiliaryLayerIDs] set=-12900 copy=0 count=0
AVE HEVC length=16 encode: prepare=0 pixel=0 encode=0
AVE HEVC AuxiliaryLayerProperties set=-12900 copy=0 count=0
```

## Interpretation

This is a fresh confirmation that two small public array properties cross the
VideoToolbox hardware-encoder boundary on the A15 target. It does **not** show
that either value populates the `AVE_Client_CheckInfo` fields identified in the
24A446→24B119 diff (`pInfo+0x420`, `+0x510`, `+0x768`, `+0x1888`, or the
`+0x4350` record table). The rejected length-16 and structured-property cases
also provide no route to those fields.

No crash, pointer disclosure, memory corruption, kernel read/write,
credential mutation, or uid transition was observed. The AVE session-config
candidate remains unresolved statically, but this particular public-property
route is bounded at the app-facing API.

## Verdict

```text
device reachability: confirmed for bounded auxiliary arrays
candidate write sink: not reached/proven
kread backend: NONE
kwrite backend: NONE
uid-0: not observed
```
