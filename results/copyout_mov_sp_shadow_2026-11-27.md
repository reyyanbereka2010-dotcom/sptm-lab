# `mov x0, sp` copyout analyzer-gap recheck — 24A446 and 24B156

<!--
[INPUT]: the hash-pinned 24A446 and 24B156 decompressed kernelcaches, the
         existing stack analyzer, and the in-memory SP-base shadow wrapper.
[OUTPUT]: records direct `mov x0, sp` coverage gaps, shadow-recovered rows,
          analyzer-rule classifications, and the retained OPEN boundary.
[POS]: host-only coverage recheck for the kern-rw campaign. It does not claim
       a kernel disclosure, kernel write, or arbitrary read/write primitive.
-->

Date: 2026-11-27
Mode: host-only static analysis; no device operation
Machine result: `copyout_mov_sp_shadow_2026-11-27.json`
Direct-pattern companion: `copyout_mov_sp_gap_2026-11-27.json`
Manual review: `copyout_mov_sp_manual_review_2026-11-27.json`

## 1. Method

The existing analyzer documentation states that `mov x0, sp` resolves to
stack offset zero. The implementation starts its `SP` map empty and copies a
register source only when that source already exists in the map. The direct
`sp` source therefore does not reach `SP["x0"]`.

The recheck used an in-memory shadow copy of the analyzer. The only semantic
change was:

    SP = {}

to:

    SP = {"sp": 0}

No repository analyzer file was changed. The shadow ran with the same
hash-pinned artifacts, build-specific copyout endpoints, function-start cache
reset, and endpoint-count gate as the main wrapper. Every shadow artifact is
marked `coverage_status: OPEN`.

## 2. Measured result

| Build | Calls | Baseline stack | Baseline non-stack | Shadow stack | Newly resolved | Coordinate-model exact | Uncertain | Shadow candidates | Status |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 24A446 | 550 | 292 | 258 | 331 | 39 | 25 | 14 | 0 | `OPEN` |
| 24B156 | 548 | 290 | 258 | 329 | 39 | 25 | 14 | 0 | `OPEN` |

[O] The accounting identity holds in both artifacts:

    shadow_stack = baseline_stack + newly_resolved

[O] A direct-pattern census found 45 `mov x0, sp` sites per build. Forty-two
of those per build were currently classified as non-stack. Thirty-nine per
build had the direct `mov x0, sp` as the last write to `x0` before copyout and
were recovered by the shadow. The remaining direct-pattern rows did not meet
that last-definition condition.

The direct-pattern companion JSON has SHA-256
`21ec3a41c086d51b1d43519fac034f1c7bb26b8808243084e5e7130c7bfedbf3`. The
shadow JSON has SHA-256
`926a93e08cdb6c9174e9edd4fb8c40c6bad7ddf63cf3267e4974972d2ddd6b7d`.

## 3. Recovered-row classification

The shadow classification below is the existing analyzer rule applied after
the in-memory SP-base initialization. It is not a security verdict.

| Shadow bucket | Coordinate-model exact | Uncertain | Total per build |
|---|---:|---:|---:|
| `clean-direct` rule coverage | 18 | 0 | 18 |
| `clean-via-call` rule coverage | 2 | 3 | 5 |
| `undecidable-length` | 5 | 4 | 9 |
| `sp-moved` | 0 | 7 | 7 |
| Total | 25 | 14 | 39 |

[O] The shadow produced zero candidate rows in both builds. The 14 uncertain
rows per build remain unresolved. The component signals overlap: seven have
the analyzer's stack-movement stop, four have an unresolved or out-of-range
length, and five contain stack-memory writeback that the original coordinate
predicate did not count. Three of those five also fall in the call-covered
bucket.

The complete row-level provenance is in the JSON result. Each recovered row
contains the build, kernel SHA-256, endpoint, copyout address, function start,
baseline and shadow source offsets, shadow length state, stack-movement signal,
last `x0` write, direct `mov x0, sp` observations, explicit `sp` writes,
stack-memory writeback observations, and the rule bucket.

## 4. Security interpretation

[O] The direct `mov x0, sp` form is a real data-flow coverage defect in the
current analyzer. The copyout wrapper treats `src_off is None` as a non-stack
source and stops before length, store, and call-coverage analysis. The 39
shadow-recovered rows per build were therefore outside the prior stack-source
coverage.

[I] This is a false-negative risk in the audit tool, not evidence of a kernel
memory disclosure. The shadow does not prove the actual stack coordinate on
all paths, and its rule buckets do not prove that a copied range is safe or
that any caller is reachable from an unprivileged process.

The 25 coordinate-model-exact rows are not clean negatives. They only satisfy
the shadow's narrow source-coordinate condition. The seven stack-movement
rows, four length-uncertain rows, and five writeback-affected rows remain
explicitly OPEN. No row was promoted to a
kernel read, kernel write, or arbitrary-R/W finding.

## 5. Next bounded check

Keep the lead OPEN. The next host-only step is manual disassembly review of the
39 recovered rows per build, with three separate outcomes:

1. source coordinate confirmed and full store/length proof available;
2. source coordinate recovered but path, stack, or length proof incomplete;
3. direct pattern not the effective copyout source after all data-flow steps.

Only the first outcome can enter a later covered negative or candidate review.
The other outcomes remain OPEN. A device test is not justified by this
analyzer-coverage result alone.

## 6. Tooling and device boundary

The pre-run and post-run iOS tooling checks used:

    /opt/homebrew/bin/python3 /Users/USER/.codex/plugins/cache/claude-cowork/reverse-engineering/2.2.3/skills/reverse-engineering/scripts/check_tools.py --task ios

The installed-tool result was 21/66 known tools and 4/5 iOS tools present.
Present: `plutil`, `codesign`, `otool`, and `lipo`. Missing: `class-dump`.

MiPhone was checked through read-only inventory and was online and paired as
iPhone14,6. No install, launch, flash, restore, reboot, or firmware operation
was performed.

