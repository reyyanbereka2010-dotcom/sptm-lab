# G14 decmpfs value-recurrence recheck — no build-resolved pointer leak

<!--
[INPUT]: depends on 30 archived decmpfs read-back buffers from the 24A446
         device runs, including hostile, groomed, re-established, and raw
         recheck captures.
[OUTPUT]: records a cross-file value-recurrence scan that tests whether a
          pointer remains usable when its byte offset moves between buffers.
[POS]: host-analysis note for the G14 read-side branch. It distinguishes a
       bounded disclosure from a build-resolved kernel address oracle.
-->

Date: 2026-11-23  
Build range: iOS 27.0.1 / `24A446` kernelcache  
Analysis: host-only; no device state was changed.

## Question

The existing classifier primarily checks recurrence at the same byte offset.
This pass asks the broader question: does the same high-half qword recur at a
different offset across independent buffers, and does it resolve into the
actual 24A446 kernelcache image range?

## Input and method

The scan read all `*.bin` files in these archived result directories:

```text
results/g14_decmpfs_krwprep_2026-11-22
results/g14_decmpfs_groom_ports_2026-11-22
results/g14_decmpfs_read_positive_2026-11-21
results/g14_decmpfs_reestablish_2026-11-22
results/decmpfs_raw_recheck_2026-11-22
```

It decoded little-endian qwords at 8-byte offsets, counted broad values with
top 16 bits `0xffff`, excluded the known all-ones and simple sentinel values,
then checked every qword against the exact A446 image envelope previously
used by the pointer audit:

```text
0xfffffff007004000 <= value < 0xfffffff00b04c000
```

## Results

```text
files: 30
broad high-half qwords: 2184
distinct broad high-half values: 147
values occurring in at least two different files: 19
exact A446 kernelcache image-range matches: 0
```

The repeated values were low-information patterns such as
`0xffffffffffffffd0`, `0xffffffff89abcdef`, and field-like words with zero
or sign-extended low halves. They occurred at different offsets and did not
resolve into any A446 `__TEXT`, `__TEXT_EXEC`, `__DATA`, or related image
segment. The repeated values therefore do not supply a build-resolved kernel
address.

## Classification

| Question | Result | Grade |
|---|---|---|
| Does a qword recur across files despite moving offsets? | Yes, 19 broad high-half values do. | Observation only. |
| Does any recurring qword resolve into the exact A446 kernelcache range? | No; 0 matches. | Clean negative for a build-resolved pointer leak. |
| Does the disclosure select an arbitrary kernel address? | No address selector or image pointer was observed. | Clean negative for this escalation step. |
| Does the disclosure write or mutate kernel state? | No. | Clean negative for write escalation in this data set. |

The decmpfs bug remains a clean bounded disclosure. This recheck does not
reclassify it as arbitrary `kread`; it removes the moving-offset value-
recurrence hypothesis as a route to a stable A446 pointer. Further work would
need a new source of address selection or a separate write primitive.

