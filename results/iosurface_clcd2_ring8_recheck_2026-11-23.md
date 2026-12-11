# IOSurface AppleCLCD2 filtered recheck — clean negative for the openable class schedule

<!--
[INPUT]: depends on the run-local `clcd2_ring8_2026-11-23` console and
NDJSON, the installed ReclaimA15 v16 harness, and the iOS 27.0.1 / 24A446
MiPhone state.
[OUTPUT]: records the AppleCLCD2 filtered candidate result and states the
actual number of openable clients instead of inferring it from the requested
ring size.
[POS]: device-result note for the IOSurface typed-replacement branch. It
closes this one-openable-class schedule and leaves arbitrary kernel R/W open.
-->

Date: 2026-11-23  
Device: MiPhone, iPhone SE (3rd generation), `iPhone14,6`  
OS: iOS 27.0.1, build `24A446`  
Harness: `com.example.iosurface-reclaim.miphone`  
Harness source: `main.reclaim.v16.m`, SHA-256
`ce5e99047a4ca7f5f49ee5f8a157a9f990964fb3761a998847dfbcce895da85`  
Device action: launched the already-installed harness only. No app install,
IPSW flash, restore, update, or new iOS image was used.

## Question

Can the filtered `AppleCLCD2` candidate path replace the freed IOSurface
client during the known in-flight selector-17 window and produce a controlled
pointer or kernel R/W signal?

## Exact run

```text
./results/iosurface_reclaim_miphone_2026-11-18/devrun.sh \
  clcd2_ring8_2026-11-23 65 \
  --mode staged --tag clcd2_ring8_2026-11-23 --dur 4 \
  --staged-pregap 1000 --staged-gap 0.02 --staged-inflight 1 \
  --broadcast 1 --reclaim 8 --reclaim-ring 8 \
  --reclaim-release-test --reclaim-kind cand \
  --reclaim-class AppleCLCD2 --struct-in 24 \
  --pat 0xfffffff000700018 --exit-after 40 \
  --hammer 16 --hammer-win 4
```

The run-local build row confirms `stagedInflight=1`, `reclaimN=8`,
`reclaimRing=8`, `reclaimKind=cand`, and `reclaimClass=AppleCLCD2`.

## Actual allocation coverage

The requested ring size was not the achieved ring size. Every run-local fill
record reported:

```text
kind=cand got=1 pool=1 cls=AppleCLCD2
```

The device exposed one openable `AppleCLCD2` client for this harness. The run
completed 115 in-flight victim rounds and repeated the one-client filtered
reclaim attempt after each close. The evidence therefore covers a repeated
one-openable-client schedule, not eight simultaneously held AppleCLCD2
objects.

## Observed evidence

- The run-local console recorded the v16 source hash above.
- The marker region and process VM-region map were emitted before the test.
- The victim used `staged-inflight=1`, so selector-17 workers were still live
  when the victim connection closed.
- The run recorded 115 victim close records and 115 controlled GPU walks.
- Every controlled walk returned `st=4`.
- Every ring-release walk after draining the prior candidate returned `st=4`.
- The console reached `staged done rounds=115`, `@summary`, and
  `exit-after reached`.
- `panics_new.txt` is empty and `console.rc` is `rc=0`.
- No nonzero `x0`, kernel pointer, controlled pattern value, wedge, or
  kernel-side write effect appeared in the run-local receipt.

The authoritative run-local files are:

- `results/iosurface_reclaim_miphone_2026-11-18/devruns/clcd2_ring8_2026-11-23/console.log`
- `results/iosurface_reclaim_miphone_2026-11-18/devruns/clcd2_ring8_2026-11-23/reclaim.clcd2_ring8_2026-11-23.607.ndjson`
- `results/iosurface_reclaim_miphone_2026-11-18/devruns/clcd2_ring8_2026-11-23/panics_new.txt`
- `results/iosurface_reclaim_miphone_2026-11-18/devruns/clcd2_ring8_2026-11-23/console.rc`

## Verdict

**Clean negative for the repeated one-openable-AppleCLCD2 schedule.** The
filtered candidate was exercised during the known in-flight close shape and
after each candidate drain. It did not produce the null-UAF panic, a nonzero
stale-field oracle, a controlled pointer, a kernel pointer, a wedge, an
arbitrary read, or an arbitrary write.

This does not prove that eight AppleCLCD2 objects can be held or that every
AppleCLCD2 selector path is safe. The run opened only one candidate at a time,
so the requested eight-object ring was not achieved. It also does not close
the broader same-zone `IOSurfaceRootUserClient` branch.

The persistent objective remains **no arbitrary kread, arbitrary kwrite, or
kernel PC demonstrated**.

