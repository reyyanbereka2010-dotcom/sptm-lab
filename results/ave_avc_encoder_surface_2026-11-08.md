# AppleAVE2 AVC encoder surface — 2026-11-08

## Target

- Device: iPhone14,6 / A15 (t8110)
- OS: iOS 27.0.1, build 24A446
- Helper identity after the probe: `uid=501(mobile)`
- Source: local repository helper, `ave avc`

## Live result

The helper created a hardware H.264 `VTCompressionSession` at 640x360,
prepared it, submitted four NV12 frames, waited for completion, and invalidated
the session for each bounded property case:

```text
AVE AVC [baseline] set=[] prepare=0 submitted=4 last=0 complete=0
AVE AVC [usage1] set=[EncoderUsage=0] prepare=0 submitted=4 last=0 complete=0
AVE AVC [framerate30] set=[BaseLayerFrameRate=-12900] prepare=0 submitted=4 last=0 complete=0
AVE AVC [keyint24] set=[MaxKeyFrameInterval=0] prepare=0 submitted=4 last=0 complete=0
AVE AVC [public-combo] set=[EncoderUsage=0,BaseLayerFrameRate=-12900,MaxKeyFrameInterval=0,ExpectedFrameRate=0] prepare=0 submitted=4 last=0 complete=0
```

This confirms an app-reachable hardware H.264 encoder path. It does not prove
that the IPSW `AppleAVE2` validation routine identified by the static diff is
reached: the live API crosses the VideoToolbox boundary, and the private DPB
properties that would make the candidate interesting were rejected in the
separate `ave extprops` probe.

## Static correlation

The 24A446-to-27.2 diff contains a repeated added-guard/indexed-store pattern
in `AppleAVE2`, centered on the function mapped at
`0xfffffff0084f48cc` in the 24A446 kernelcache and
`0xfffffff008520bbc` in 27.2. Its caller at
`0xfffffff0084f578c` reads encoder/session configuration bytes around offsets
`0x2a41`–`0x2a44` after the validator returns. The validator performs extensive
index checks and writes into local/session-derived arrays; the 27.2 additions
are consistent with hardening, but the current evidence does not establish an
attacker-controlled kernel write or an app-controlled path to the vulnerable
state.

## Conclusion

The AVC route is a valid reachability anchor for further static tracing, but
the bounded probe produced no crash, corruption, abnormal return, or privilege
change. This result is not uid 0 and does not justify escalating to malformed
bitstreams or unbounded fuzzing. The next useful step is to map the caller's
configuration object to the public encoder inputs and determine whether any
publicly controllable field reaches the indexed stores.
