# IOSurface 32-client in-flight same-zone ring — clean negative for replacement

<!--
[INPUT]: depends on the run-local `ios32_inflight_gap20_2026-11-23` console,
         NDJSON, panic snapshot, the installed ReclaimA15 v16 harness, and
         MiPhone running iOS 27.0.1 / 24A446.
[OUTPUT]: records whether a 32-client same-type IOSurface ring replaces the
          freed client during the known selector-17 in-flight window.
[POS]: device-result note for the IOSurface lifetime branch. It closes only
       this 32-client schedule and does not claim arbitrary kernel R/W.
-->

Date: 2026-11-23  
Device: MiPhone, iPhone SE (3rd generation), `iPhone14,6`  
OS: iOS 27.0.1, build `24A446`  
Harness: `com.example.iosurface-reclaim.miphone`, ReclaimA15 v16  
Device action: launched the already-installed harness only. No app install,
IPSW flash, restore, update, reboot, or new iOS image was used.

## Question

The eight-client in-flight ring reached the known null-UAF oracle but did not
replace `client+0xd8`. This cell increases the same-type reclaimer ring to 32
objects while keeping the selector-17 worker in flight.

## Exact run

```text
./results/iosurface_reclaim_miphone_2026-11-18/devrun.sh \
  ios32_inflight_gap20_2026-11-23 75 \
  --mode staged --tag ios32_inflight_gap20_2026-11-23 --dur 4 \
  --staged-pregap 1000 --staged-gap 0.02 --staged-inflight 1 \
  --broadcast 1 --reclaim 32 --reclaim-ring 32 \
  --reclaim-release-test --reclaim-kind ios --struct-in 24 \
  --pat 0xfffffff000700018 --exit-after 40 \
  --hammer 16 --hammer-win 4
```

The run-local console reported:

```text
staged start dur=4 gap=0.020s inflight=1 broadcast=1 reclaimRing=32
staged done rounds=130
exit-after reached
The app terminated with the exit code 0.
```

The run-local NDJSON recorded 130 fills. Every fill reached `got=32,pool=32`.
It recorded 130 GPU walks and 129 ring-release walks; all 259 status values
were `st=4`. `panics_new.txt` contained zero lines, and the device stayed
available.

## Classification

| Lead | Result | Grade |
|---|---|---|
| 32-client same-type replacement | No replacement signal in 130 rounds. | Clean negative for this schedule. |
| Controlled pattern `0xfffffff000700018` reaching the consumer | Not observed. | Clean negative for this schedule. |
| Non-null stale `client+0xd8` dereference | Not observed. | Clean negative for this schedule. |
| Kernel pointer disclosure | Not observed. | Clean negative for this schedule. |
| Arbitrary `kread` or `kwrite` | Not observed. | Clean negative for this schedule. |
| Harness survival | Completed normally with no new panic. | Clean positive for the survival oracle. |

This removes the 32-client ring, 20-ms gap, 1,000-unit pre-gap, sixteen-hammer
cell as a replacement route. It does not close the broader in-flight allocator
question: the known null-UAF schedule remains reachable, and allocator/type
selection across other timing cells is not proven exhaustive. The result does
not turn the null-UAF denial of service into a read or write primitive.

## Evidence

- Console: `results/iosurface_reclaim_miphone_2026-11-18/devruns/ios32_inflight_gap20_2026-11-23/console.log`
- Run trace: `results/iosurface_reclaim_miphone_2026-11-18/devruns/ios32_inflight_gap20_2026-11-23/reclaim.ios32_inflight_gap20_2026-11-23.626.ndjson`
- Panic diff: `results/iosurface_reclaim_miphone_2026-11-18/devruns/ios32_inflight_gap20_2026-11-23/panics_new.txt`
- Runner log: `results/iosurface_reclaim_miphone_2026-11-18/devruns/ios32_inflight_gap20_2026-11-23/devrun.log`

