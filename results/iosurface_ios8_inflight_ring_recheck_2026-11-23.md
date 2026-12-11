# IOSurface 8-client in-flight ring — clean UAF positive, R/W negative

<!--
[INPUT]: depends on the run-local `ios8_inflight_ring_2026-11-23` console,
NDJSON, panic report, and the installed ReclaimA15 v16 harness.
[OUTPUT]: records the missing eight-client selector-17-in-flight schedule and
separates the reachable null-UAF oracle from controlled replacement and R/W.
[POS]: device-result note for the IOSurface selector-17 lifetime branch. It
confirms the null-UAF oracle and does not claim arbitrary kernel R/W.
-->

Date: 2026-11-23  
Device: MiPhone, iPhone SE (3rd generation), `iPhone14,6`  
OS: iOS 27.0.1, build `24A446`  
Harness: `com.example.iosurface-reclaim.miphone`, ReclaimA15 v16  
Harness source SHA-256:
`ce5e99047a4ca7f5f49ee5f8a157a9f990964fb3761a998847dfbcce895da85`  
Device action: launched the already-installed harness only. No app install,
IPSW flash, restore, update, or new iOS image was used.

## Question

Does the missing eight-client, selector-17-in-flight ring produce a controlled
same-zone replacement, or only the existing null stale-client dereference?

## Exact run

```text
./results/iosurface_reclaim_miphone_2026-11-18/devrun.sh \
  ios8_inflight_ring_2026-11-23 70 \
  --mode staged --tag ios8_inflight_ring_2026-11-23 --dur 4 \
  --staged-pregap 1000 --staged-gap 0.02 --staged-inflight 1 \
  --broadcast 1 --reclaim 8 --reclaim-ring 8 \
  --reclaim-release-test --reclaim-kind ios --struct-in 24 \
  --pat 0xfffffff000700018 --exit-after 40 \
  --hammer 16 --hammer-win 4
```

The build row confirms `stagedInflight=1`, `reclaimN=8`, `reclaimRing=8`,
`reclaimReleaseTest=1`, and `reclaimKind=ios`.

## Observed schedule

The harness opened `got=8,pool=8` same-zone `IOSurfaceRootUserClient`
reclaimers. It completed three victim-close rounds before the kernel panic:

```text
round 1: close ok=1; fill got=8,pool=8; controlled walk st=4
round 2: close ok=1; fill got=8,pool=8; controlled walk st=4
round 3: close ok=1; fill got=8,pool=8
```

The first two rounds also completed their post-drain walks with `st=4`.
Round three ended during the next in-flight schedule. CoreDevice reported a
remote-process connection invalidation because the device produced a new panic.
The runner captured `console.rc=1` and one new panic receipt.

## Panic oracle

The new report is:

```text
panic-full-2026-11-23-003726.0002.ips
```

Its saved state contains:

```text
pc   = 0xfffffff04e736014
lr   = 0xfffffff04e152060
x0   = 0x0000000000000000
far  = 0x0000000000000008
esr  = 0x0000000096000005
```

The backtrace contains `IOSurface`, `IOGPUFamily`, and `AGXG14P`. The
faulting address is `x0+8`, matching the known IOSurface stale-client lock
consumer. The value is null, not a controlled candidate pointer or a kernel
address. The panic therefore confirms that selector-17 teardown can reach the
null stale-client dereference under this in-flight eight-client schedule.

## Classification

| lead | status | boundary |
|---|---|---|
| selector-17 in-flight stale-client dereference | CLEAN POSITIVE | null UAF panic at `far=x0+8` |
| eight-client same-zone replacement | CLEAN NEGATIVE for this run | `x0=0`; no non-null reclaimed object |
| controlled pattern reaching the consumer | CLEAN NEGATIVE for this run | no `0xfffffff000700018` value in the panic state |
| arbitrary `kread` | CLEAN NEGATIVE for this run | null dereference only; no selected address read |
| arbitrary `kwrite` | CLEAN NEGATIVE for this run | no controlled destination or write effect |

This is a clean positive for the reachable UAF/denial-of-service oracle and a
clean negative for controlled replacement and kernel R/W in the tested three
rounds. It does not close every in-flight allocator schedule. It also does not
turn the null UAF into a non-null kernel pointer or an arbitrary read/write
primitive.

Receipts:

- `results/iosurface_reclaim_miphone_2026-11-18/devruns/ios8_inflight_ring_2026-11-23/console.log`
- `results/iosurface_reclaim_miphone_2026-11-18/devruns/ios8_inflight_ring_2026-11-23/panic-full-2026-11-23-003726.0002.ips`
- `results/iosurface_reclaim_miphone_2026-11-18/devruns/ios8_inflight_ring_2026-11-23/panics_new.txt`

The persistent app-data pull contained older NDJSON files from the installed
harness, but no current run-tagged receipt was emitted before the panic. The
console and panic report are the authoritative receipts for this three-round
run.

