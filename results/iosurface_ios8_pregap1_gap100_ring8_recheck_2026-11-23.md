# IOSurface eight-client pre-gap recheck — exact schedule clean negative

<!--
[INPUT]: depends on the already-installed ReclaimA15 v16 harness, the MiPhone
         iPhone14,6 / iOS 27.0.1 / 24A446 device, and the run-local console
         and NDJSON receipts.
[OUTPUT]: records one bounded same-zone IOSurface schedule and its negative
          result for non-null replacement, kernel disclosure, and R/W.
[POS]: device-result note for the IOSurface selector-17 lifetime branch. It
       narrows the open timing space and does not claim branch closure.
-->

Date: 2026-11-23  
Device: MiPhone, iPhone SE (3rd generation), `iPhone14,6`  
OS: iOS 27.0.1, build `24A446`  
Harness: already-installed ReclaimA15 v16, source SHA
`ce5e99047a4ca7f5f49ee5f8a157a9f9909646fb3761a998847dfbcce895da85`  
Device action: launched the existing bundle only. No app install, IPSW flash,
restore, update, or new iOS image was used.

## Question

Does the same-zone IOSurface selector-17 schedule produce a controlled
non-null replacement or a kernel read/write result when the eight-client ring
is opened after a 1 ms pre-gap, with a 100 ms staged gap and eight hammer
threads?

## Exact run

```text
./results/iosurface_reclaim_miphone_2026-11-18/devrun.sh \
  ios8_pregap1_gap100_ring8_2026-11-23 70 \
  --mode staged --tag ios8_pregap1_gap100_ring8_2026-11-23 --dur 6 \
  --staged-pregap 1000 --staged-gap 0.1 --staged-inflight 1 \
  --broadcast 1 --reclaim 8 --reclaim-ring 8 \
  --reclaim-release-test --reclaim-kind ios --struct-in 24 \
  --pat 0xfffffff000700018 --exit-after 45 \
  --hammer 8 --hammer-win 4
```

The runner reported that the device was reachable and unlocked. It launched
the existing installed harness, pulled the run artifacts, found no new panic,
and returned `rc=0`. The run-local receipt is:

```text
results/iosurface_reclaim_miphone_2026-11-18/devruns/ios8_pregap1_gap100_ring8_2026-11-23/
```

The current-run NDJSON is:

```text
Documents/reclaim.ios8_pregap1_gap100_ring8_2026-.623.ndjson
```

The application truncated the tag in the filename. The first build record
confirms the requested parameters:

```text
mode=staged
stagedInflight=1
stagedPreGap=1000
reclaimN=8
reclaimRing=8
reclaimReleaseTest=1
reclaimKind=ios
```

## Run-local observations

The run opened the requested eight-client ring on every visible fill:

```text
staged start dur=6 gap=0.100s inflight=1 broadcast=1 reclaimRing=8
fill: got=8,pool=8
```

The staged loop completed `55` rounds. The controlled GPU walk and the
release-test walk returned `st=4` throughout the run. The final run-local
markers were:

```text
staged done rounds=55
exit-after reached
```

`panics_new.txt` is empty. The runner also reported:

```text
no new panic
VERDICT: NO-PANIC-COMPLETED
console rc: rc=0
```

The runner also pulled 68 historical NDJSON files from the application
Documents directory. Its aggregate counts therefore include older schedules.
This report grades only the current-run console and the current tagged NDJSON,
not those aggregate counts.

## Grade

**CLEAN NEGATIVE — exact bounded schedule.** The 1 ms pre-gap, 100 ms staged
gap, eight-client IOSurface ring, eight hammer threads, and release-test cell
completed 55 rounds without a panic, non-null replacement, controlled-pattern
observation, kernel pointer result, arbitrary read, arbitrary write,
credential mutation, UID transition, or privilege transition.

This result narrows the timing space. It does not close the broader same-zone
IOSurface branch, prove every selector-17 lifetime path safe, or establish a
kernel R/W primitive. The existing selector-17 null-dereference positive and
the unresolved allocator-schedule question remain separate leads.

Receipt: `results/iosurface_ios8_pregap1_gap100_ring8_recheck_2026-11-23.md`.

