# krw repeat receipt — 2026-11-27

Device: iPhone14,6 build `24A446` (pinned)  
Vector: `chunked-produce0-one`  
Verdict: **NO_STABLE_OFFSET**  
kread backend: NONE · kwrite backend: NONE

## Parity (host recomputation vs device statistics)

| field | host | device |
|---|---|---|
| samples | 6 | 6 |
| kernel_words | 56 | 56 |
| sentinel_words | 1 | 1 |
| pointer_like | 2 | 2 |
| high_fill | 11 | 11 |
| unique_kernel_offsets | 56 | 56 |
| stable_count | 0 | 0 |

## Device output

```text
krw repeat — samples=6 gap=400ms vector=chunked-produce0-one
  run 1: read=131072B
  run 2: read=131072B
  run 3: read=131072B
  run 4: read=131072B
  run 5: read=131072B
  run 6: read=131072B
pointer values (top 2): 0xfffffff000000742 x1 0xfffffff06626f936 x1
samples=6 words/sample=16384 kernel-shaped=56 (sentinel=1 pointer-like=2 high-fill=11) unique-kernel-offsets=56
within-run stable-same-offset=0 jaccard min=0.000 avg=0.000
cross-run (vs previous ledger record) matching pairs=0 
verdict: NO_STABLE_OFFSET
kread promotion: REFUSED — bounded disclosure has no address selector
KRW_JSON {"schema":1,"build":"24A446","device":"iPhone14,6","vector":"chunked-produce0-one","samples":6,"words_per_sample":16384,"kernel_words":56,"sentinel_words":1,"pointer_like":2,"high_fill":11,"unique_kernel_offsets":56,"stable_count":0,"stable":[],"sample_files":["chunked-produce0-one_s1.bin","chunked-produce0-one_s2.bin","chunked-produce0-one_s3.bin","chunked-produce0-one_s4.bin","chunked-produce0-one_s5.bin","chunked-produce0-one_s6.bin"],"pointer_values":[{"val":"0xfffffff000000742","n":1},{"val":"0xfffffff06626f936","n":1}],"jaccard_min":0.0000,"jaccard_avg":0.0000,"cross_run_matches":0,"verdict":"NO_STABLE_OFFSET"}
```

## Host recomputation

```json
{
  "samples": 6,
  "words_per_sample": 16384,
  "kernel_words": 56,
  "sentinel_words": 1,
  "pointer_like": 2,
  "high_fill": 11,
  "unique_kernel_offsets": 56,
  "stable": [],
  "jaccard_min": 0.0,
  "jaccard_avg": 0.0
}
```
