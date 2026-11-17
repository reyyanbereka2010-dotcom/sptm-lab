# AppleAVE2 NTL ordering recheck — 2026-11-08

The local helper was corrected to match the external repository's ordering:
set `EncoderUsage=1`, then set `NumberOfTemporalLayers`, using a fresh HEVC
hardware session for each rung. The bounded ladder completed on iPhone14,6 /
iOS 27.0.1 / 24A446:

```text
AVE NTL [1]: EncoderUsage=0 setter=0 prepare=0
AVE NTL [7]: EncoderUsage=0 setter=0 prepare=0
AVE NTL [13]: EncoderUsage=0 setter=0 prepare=0
AVE NTL [15]: EncoderUsage=0 setter=0 prepare=0
```

The setter status alone is not sufficient evidence that the requested value
reached AppleAVE2. The guarded threshold wrapper was then run at `N=16463`:

```text
AVE probe: N=16463 VTSessionSetProperty=0 readback=1
AVE probe: N=16463 prepare → noErr
AVE probe: INVALID — the session holds readback=1, not N=16463.
ave probe: NOT CONFIRMED — requested N was not retained
```

The setter-only variant also survived at `N=16463` while reporting
`copyProperty=readback=1`. Post-run identity remained `uid=501(mobile)`.

Conclusion: the safe rungs demonstrate that the public setter returns success
after the correct prerequisite, but the large value still normalizes to 1 on
this build. The historical AVE threshold remains unverified on this device;
no panic-band value was fired and no kernel write or uid transition occurred.
