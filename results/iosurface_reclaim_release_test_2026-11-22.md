<!--
[INPUT]: staged IOSurface UAF run with bounded reclaimer rotation, a deferred-free pre-gap, and
        post-drain controlled walks.
[OUTPUT]: records the falsifiability result for live-reclaimer masking and the content-control grade.
[POS]: continuation report for the IOSurface kernel-R/W investigation; it does not claim an
       arbitrary kernel read or write.
-->

# IOSurface ring release-test — iOS 27.0.1 / 24A446

Date: 2026-11-22  
Device: MiPhone, iPhone SE (3rd generation), A15  
OS: iOS 27.0.1, build 24A446  
OS operation: no flash, restore, update, or firmware change

## Test

The run used the valid 24-byte selector-17 input shape, filled with the
candidate value found by the own-task pointer scan. The reclaimer set rotated
at eight live IOSurfaceRoot clients per round. A 1000-microsecond deferred-free
pre-gap was inserted after victim close.

```text
--mode staged --dur 4 --staged-pregap 1000 --staged-gap 0.02
--staged-inflight 1 --broadcast 1 --reclaim-ring 8
--reclaim-release-test --reclaim-kind ios
--struct-in 24 --pat 0xfffffff000700018 --exit-after 40
```

The source SHA-256 was:

```text
71beb869af1140b1a85b2f35c424fdfe3d9cf1be4f0f921f57a921e282e0d0fa
```

## Observed result

- 114 reclaimer fills.
- 113 bounded ring drains.
- 113 post-drain `ring-release-walk` calls.
- 112 rounds had `ok=1`; two rounds had no completed async call because the
  close happened before the worker produced a result.
- Every reclaimer fill returned `got=8, pool=8`.
- Every post-drain release walk returned `st=4`.
- The process reached `exit-after` at approximately 40 seconds.
- No new panic was collected.

The release walk occurs after the previous live reclaimer set is closed and
before the next victim connection opens. Therefore this run did not leave the
prior reclaimer alive while testing the post-drain oracle.

## Verdict

**CLEAN NEGATIVE for persistent same-zone replacement under this pre-gap,
valid-input, bounded-ring schedule.** The test specifically falsifies the
explanation that the preceding no-panic run was caused only by a live
reclaimer masking a persistent dangling node.

This does not close the historical nonzero user-pointer branch. It also does
not demonstrate a kernel read, kernel write, address selection, or a UID
transition. The candidate marker `0xfffffff000700018` did not appear in
`client+0xd8`; the run remained a normal `st=4` walk after each drain.

Evidence: [console trace](</path/to/sptm-lab/results/iosurface_reclaim_miphone_2026-11-18/devruns/struct24_pregap_release_2026-11-22/console.log>), [persistent NDJSON](</path/to/sptm-lab/results/iosurface_reclaim_miphone_2026-11-18/devruns/struct24_pregap_release_2026-11-22/reclaim.struct24_pregap_release_2026-11.504.ndjson>), [source](</path/to/sptm-lab/results/iosurface_reclaim_miphone_2026-11-18/main.reclaim.v16.m>)
