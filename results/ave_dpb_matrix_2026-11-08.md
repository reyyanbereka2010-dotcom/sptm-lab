# AppleAVE2 bounded DPB matrix — 2026-11-08

Target: MiPhone, iPhone14,6 / A15 / iOS 27.0.1 / build 24A446.

Commands run through the repo helper:

```text
ave dpb
ave public
ave ntl
```

Observed results:

```text
AVE DPB [baseline] ... prepare=0 pixel=0 encode=0
AVE DPB [usage1-rc1] set=[EncoderUsage=0,RCMode=-12900] ...
AVE DPB [usage16-rc1] set=[EncoderUsage=-12900,RCMode=-12900] ...
AVE DPB [userdpb16] set=[UserDPBFramesForFaceTime=-12900] ...
AVE DPB [dpbrequirements4] set=[DPBRequirements=-12900] ...
AVE DPB [dpbelem4] set=[DPBElem=-12900] ...
AVE DPB public [public-combo] ... prepare=0 pixel=0 encode=0
AVE NTL: value=1 setter=0
AVE NTL: value=3 setter=0
AVE NTL: value=4 setter=0
AVE NTL: value=8 setter=0
AVE NTL: value=16 setter=0
AVE NTL: prepare=0
```

`-12900` is the unsupported-property result. The private DPB property
combination needed by the external AppleAVE candidate was not reachable; the
public matrix only exercised ordinary encodes. No panic-band value, kernel
write, or uid-0 transition was observed.
