# AppleAVE2 NTL ladder — local A15 check

## Scope

This is a bounded reachability check derived from the external
`ios27-research-exploits` `HEVCProbe.swift` ladder. It does not use a panic-band
value and does not attempt a kernel write.

## Device result

The installed build was tested through the local SPBY SSH channel on the
connected iPhone14,6 / t8110 / iOS 27.0.1 (24A446):

```text
uid=501(mobile) euid=501(mobile) gid=501(mobile)
AVE NTL: value=1 setter=0
AVE NTL: value=3 setter=0
AVE NTL: value=4 setter=0
AVE NTL: value=8 setter=0
AVE NTL: value=16 setter=0
AVE NTL: prepare=0
AVE NTL: no panic-band value used; no kernel write attempted
```

The older local `ave probe` path requested 16463 but read back the normalized
value `1`, so it correctly refused to treat that as proof that the requested
count reached the driver. The external-style setter-only ladder avoids that
false inference and establishes only that the low values are accepted.

## Result

No kernel read/write, credential modification, or uid transition was observed.
The process remains uid 501. The external report's later AppleAVE analysis
classifies the high-count fill as bounded by its own mapping, not as a useful
neighboring-object overwrite.
