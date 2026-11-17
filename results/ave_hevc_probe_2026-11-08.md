# AppleAVE2 HEVC parameter-set probe — 2026-11-08

Target: iPhone14,6 / A15 / iOS 27.0.1 / 24A446, SPBY app uid 501.

The repository now contains a bounded hardware-only probe in
`JBApp/AVEHEVCProbe.swift`, exposed as `ave hevc`. It builds a baseline HEVC
sample from the hardware encoder, substitutes crafted VPS NAL units in the
format description, requires a hardware decompression session, and submits
one frame per vector. It does not set `NumberOfTemporalLayers`, use private
DPB keys, or enter the known AVE panic band.

Observed output:

```
AVE HEVC: hardware decode supported=true
AVE HEVC: baseline parameter-set bytes=73
AVE HEVC: base hardware session=0 (0x00000000)
AVE HEVC: base decodeSubmit=0 frame=0 image=true
AVE HEVC: vpsid15 hardware session=0 (0x00000000)
AVE HEVC: vpsid15 decodeSubmit=0 frame=0 image=true
AVE HEVC: sets17c hardware session=0 (0x00000000)
AVE HEVC: sets17c decodeSubmit=0 frame=0 image=true
AVE HEVC: sets64c hardware session=0 (0x00000000)
AVE HEVC: sets64c decodeSubmit=0 frame=0 image=true
AVE HEVC: sets255c hardware session=0 (0x00000000)
AVE HEVC: sets255c decodeSubmit=0 frame=0 image=true
AVE HEVC: sub7 format rejected by CoreMedia
```

`vpsid15` is the control: the substituted VPS names id 15 while the SPS
references id 0. A decoder consuming the substituted VPS should not produce
the baseline image. The successful hardware decode therefore does not establish
that these format-description vectors reach AppleAVE2's parser. The layer-set
vectors are likewise only userspace acceptance evidence, not a write or crash.

Verdict: this route remains unproven and is not a kernel-write/ucred-patch
primitive. The live uid check remained `uid=501`, `euid=501`.
