# Five-track UID-0 recheck — 2026-11-08

Target: iPhone14,6 / A15 / iOS 27.0.1 / build 24A446, helper process uid 501.

The installed repository helper completed its bounded `fivetrack` run:

* SPTM/VideoToolbox: 12 hardware formations; 12 trials labelled `pte`, but
  `pte_structured=false` for all, so zero hits.
* NECP resolver-signature path: only `EINVAL`, `ENOENT`, or
  `ENOPROTOOPT`; no parser write signal.
* IOSurface notification path: 3,358,445 selector-17 calls and 51,697
  create/drop cycles; no panic or stale-object replacement.
* IMF/CLCD path: selector 15 had zero successes across 300 iterations; the
  process survived.
* ImageIO ASTC arm did not run because its device corpus directory is absent.

The helper remained alive throughout. The immediate root probe afterward was:

```text
setuid(0) -> rc=-1, errno=1 (Operation not permitted)
getuid() still 501
```

No kernel read/write, credential mutation, or uid-0 transition was observed.
