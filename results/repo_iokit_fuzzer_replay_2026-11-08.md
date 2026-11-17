# Repo IOKit fuzzer replay — iPhone14,6 / iOS 27.0.1 / 24A446

Date: 2026-11-08

The repository source `au_research/repo_fuzz/fuzzers_iokit_ios_iokit_fuzz.c`
was used as the target list and selector-fuzzing model. The live helper used
the bounded in-process equivalents (`aveuc`, `fuzzsvc`, `selsweep`, and
`cfuzz`) so the campaign stayed on one SSH connection and could be checked
after each surface.

## AppleAVE2 exact-node open sweep

The helper walked the registry and found one exact `AppleAVE2Driver` node.
Types 0 and 6–7 returned `0xe00002bd`; types 1–5 returned `0xe00002e2`.
No connection was created, so none of the two static AppleAVE2 dispatch tables
(3 selectors and 10 selectors) was reachable from the uid-501 app.

## Reachable repository surfaces

`fuzzsvc max=48 4 AppleJPEGDriver AppleM2ScalerCSCDriver H1xANELoadBalancer`
completed 5760 calls without a crash or helper loss. AppleJPEG selectors 0/2
returned success with zeroed shapes; selectors 1/3/5/7 returned normal driver
errors; the scaler and ANE surfaces returned their expected validation/status
codes.

`selsweep svc=AppleJPEGDriver pats=4 secs=20` completed 40 exact-shape calls.
Selector 3, shape 88-byte input/88-byte output, was content-sensitive:
zero/structured patterns produced `0xe00002cc` or `0xe00002bc`.

`cfuzz svc=AppleJPEGDriver sel=3 st=58 sto=58 iters=2000 seed=4a504547`
completed all 2000 iterations. The zeroed baseline was `0xe00002cc`; every
random-content iteration returned `0xe00002bc`. This is handler-state/content
sensitivity, not a kernel write or privilege transition.

`selsweep svc=H1xANELoadBalancer pats=4 secs=20` completed 144 calls. The
known exact shapes reached status paths (`sel0` variable 136-byte shape,
`sel0/1` 20-scalar shape, and selectors 5/6/9/10), with no crash or privileged
return. The ANE program-registration gate remains closed for uid 501.

Final live check:

```
uid=501(mobile) euid=501(mobile) gid=501(mobile)
```

Verdict: no uid-0 transition, kernel read/write primitive, or credential
mutation was demonstrated. The APVT lead remains closed on this iOS target;
the AppleAVE2 node is present but not openable, while the repository's
reachable codec/ANE surfaces remain status/error paths.
