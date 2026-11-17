# AppleAVE2 external property/spec surface — 2026-11-08

The external `iOS27-Research-Exploits` repository's extended AVE probe was
ported into `AVEKernelWriter.externalPropertySurface()` and run on the live
iPhone14,6 / A15 / iOS 27.0.1 / 24A446 helper.

Command:

```text
ave extprops
```

Direct session creation succeeded. The following setters returned `0`:

```text
NumberOfTemporalLayers=1
EncoderUsage=1
BaseLayerFrameRate=24
```

Every extended/private key returned `-12900` (`kVTPropertyNotSupportedErr`):

```text
RCMode=20
SVENum=1
SVESchedMode=7
UserDPBFramesForFaceTime=16
DPBRequirements=4
DPBElem=4
NumTemporalLayers=4
EnableTemporalScalability=1
TemporalLayerCount=4
```

The encoder specification containing the external repository's private keys
also created a session successfully, but did not expose a private property
acceptance signal. Both the direct and specification paths prepared and
submitted six frames successfully. No high temporal-layer value, panic-band
teardown, kernel-write attempt, or credential mutation was used.

The post-run shell remained:

```text
uid=501(mobile) euid=501(mobile) gid=501(mobile)
```

Verdict: the external repository's AVE DPB/SVE property route is rejected on
this A15 build at the VideoToolbox property boundary. This does not reach the
AppleAVE2 DPB count path identified in the IPSW diff.
