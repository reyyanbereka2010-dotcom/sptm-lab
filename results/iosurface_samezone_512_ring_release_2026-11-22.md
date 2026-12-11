/**
 * [INPUT]: uses the 24A446 staged-run NDJSON, host runner record, and the v19 IOSurface reclaim
 *          harness source hash for a 512-client same-zone ring.
 * [OUTPUT]: records the saturated same-zone replacement result and the post-drain falsifier.
 * [POS]: device-result note for the IOSurface UAF allocator branch; it does not claim a kernel
 *        read, kernel write, or arbitrary address primitive.
 */

# IOSurface same-zone 512-client ring — clean negative

Date: 2026-11-22  
Device: MiPhone, iPhone SE (3rd generation), iPhone14,6  
OS: iOS 27.0.1, build 24A446  
Source: `main.reclaim.v16.m`, SHA-256 `ce5e99047a4ca7f5f49ee5f8a157a9f9909646fb3761a998847dfbcce895da85`  
App: `com.example.iosurface-reclaim.miphone`  
Flash/restore/update: none

## Question

The earlier 512-client no-panic run was inconclusive because the held set reached
the harness cap and later rounds could not allocate new reclaimers. This run keeps the
same high dose but rotates a bounded 512-client same-zone ring, then walks the oracle
after the ring is drained. A live-object masking explanation predicts a different
post-drain result; a persistent reclaimed-node explanation predicts a fault or another
nontrivial oracle state after the drain.

## Exact run

```text
./results/iosurface_reclaim_miphone_2026-11-18/devrun.sh ios512_ring_release_2026-11-22 80 \
  --mode staged --tag ios512_ring_release_2026-11-22 --dur 4 \
  --staged-pregap 0 --staged-gap 0.02 --staged-inflight 1 \
  --broadcast 1 --reclaim 512 --reclaim-ring 512 \
  --reclaim-release-test --reclaim-kind ios \
  --struct-in 24 --pat 0xfffffff000700018 --exit-after 40 \
  --hammer 16 --hammer-win 64
```

## Observed evidence

- The device stayed reachable and unlocked after the prior panic reboot.
- The harness completed 55 staged rounds and reached `@summary` and `exit-after`.
- Every completed fill opened `got=512, pool=512` same-zone `IOSurfaceRootUserClient`
  reclaimers. The maximum pool was 512; no accumulation beyond the bounded ring occurred.
- The first controlled walk ran with 512 reclaimers live and returned `st=4`.
- The next 54 rounds each drained the prior 512-client set, ran a
  `ring-release-walk`, then opened a fresh 512-client set.
- All 54 post-drain walks returned `st=4`; no post-drain walk faulted or wedged.
- The victim close path completed 54 `ok=1` rounds and one round without a completed
  async reply. The run produced no new panic.
- The host runner classified the run as `NO-PANIC-COMPLETED`; the device remained on
  iOS 27.0.1 / 24A446.

## Verdict

**Clean negative for the saturated same-zone replacement schedule.** The 512-client
ring did not produce a non-null `client+0xd8` oracle, a kernel pointer, a controlled
write-shaped fault, or a persistent post-drain dangling-node effect. This resolves the
earlier 512-client no-panic result's client-cap confound for this bounded ring schedule.

No arbitrary kernel read, arbitrary kernel write, KASLR disclosure, credential mutation,
or UID transition was demonstrated. The confirmed IOSurface result remains a kernel
denial-of-service oracle; the separate bounded decmpfs disclosure remains a read-side
positive but is not arbitrary `kread64`.

## Evidence

- [persistent NDJSON](</path/to/sptm-lab/results/iosurface_reclaim_miphone_2026-11-18/devruns/ios512_ring_release_2026-11-22/reclaim.ios512_ring_release_2026-11-22.475.ndjson>)
- [runner log](</path/to/sptm-lab/results/iosurface_reclaim_miphone_2026-11-18/devruns/ios512_ring_release_2026-11-22/devrun.log>)
- [source](</path/to/sptm-lab/results/iosurface_reclaim_miphone_2026-11-18/main.reclaim.v16.m>)

