# Artifact-keyed copyout coverage gate — 24A446 and 24B156

<!--
[INPUT]: the hash-pinned 24A446 and 24B156 decompressed kernelcaches, the
         artifact-keyed copyout_artifact_gate.py wrapper, and the existing
         lab/kc stack-source analyzer.
[OUTPUT]: records the endpoint counts, stack-source coverage, clean subsets,
          unresolved subsets, optional residual rows, and cross-artifact cache
          reset for both builds.
[POS]: host-only tooling receipt for the kern-rw campaign. It classifies the
       covered scanner rule and does not claim a kernel read/write primitive.
-->

Date: 2026-11-27
Target pair: iOS 27.0.1 build 24A446 and iOS 27.2.1 build 24B156
Mode: host-only static analysis; no device operation

## 1. Command and gate

The wrapper was run with the Homebrew Python interpreter that supplies the
required Capstone module:

    /opt/homebrew/bin/python3 copyout_artifact_gate.py --json /tmp/copyout_artifact_gate_2026-11-27.corrected.json

The wrapper validated each SHA-256 before analysis, used a build-specific
copyout endpoint, cleared the legacy function-start cache between artifacts,
and rejected an unexpected callsite count.

## 2. Pinned inputs

| Build | Kernelcache | SHA-256 | Copyout endpoint | Callsites |
|---|---|---|---:|---:|
| 24A446 | lab/kc/kernel-24A446.decompressed | 786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71 | 0xfffffff00a3ada3c | 550 |
| 24B156 | .analysis/27.2.1_24B156/kernel-24B156.decompressed | 7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4 | 0xfffffff00a3ee690 | 548 |

Both endpoint counts matched the expected build-specific values.

## 3. Measured coverage

| Metric | 24A446 | 24B156 |
|---|---:|---:|
| Stack-source sites | 292 | 290 |
| Constant-length sites | 251 | 249 |
| Directly initialized sites | 159 | 159 |
| Conservative call-covered sites | 17 | 17 |
| Non-stack sources outside this rule | 258 | 258 |
| Skipped after stack-pointer movement | 75 | 73 |
| Undecidable or nonconstant lengths | 41 | 41 |
| Candidate rows | 0 | 0 |

The directly initialized and call-covered subsets are clean negatives for the
scanner rule they cover. The moved-stack and undecidable-length subsets remain
OPEN. The wrapper reports:

    24A446: OPEN, unresolved coverage 116
    24B156: OPEN, unresolved coverage 114

The OPEN verdict is deliberate. Zero candidate rows do not close the skipped
or undecidable paths.

The optional `--details` mode emits the exhaustive artifact-bound row list in
`results/copyout_residual_rows_2026-11-27.json`. The row list preserves the
length-first bucket precedence and records overlapping `sp_moved` evidence
through `reason_codes`.

## 4. Why the residuals remain OPEN

### Moved-stack sites

The analyzer treats the second explicit stack-pointer adjustment as a
hard stop. It does not accumulate the stack delta, prove that the adjustment
is an epilogue or realignment, or prove that every path reaching the copyout
uses the same stack coordinate. It therefore cannot compare earlier stores
with the copied source range soundly.

Result:

    24A446: 75 moved-stack sites, 0 safely classified
    24B156: 73 moved-stack sites, 0 safely classified

### Undecidable-length sites

The analyzer cannot constant-propagate an acceptable copy length for 41 sites
in each build. The length may come from an unresolved register or memory value,
an indirect helper, a path-dependent calculation, or a clamp that the current
bounded analyzer cannot convert into a sound range proof.

Result:

    24A446: 41 OPEN length sites, 0 clean positives, 0 clean negatives
    24B156: 41 OPEN length sites, 0 clean positives, 0 clean negatives

No row in either residual set has been promoted to a vulnerability or closed
as safe. The shortest next check is a path-sensitive, build-specific analysis
that tracks the current stack coordinate and proves a length upper bound before
comparing stores with the copyout range.

## 5. Tooling and device boundary

The pre-run and post-run installed-tool checks both returned exit 0:

    python3 /Users/USER/.codex/plugins/cache/claude-cowork/reverse-engineering/2.2.3/skills/reverse-engineering/scripts/check_tools.py --task ios

Both reported 21/66 known tools and 4/5 iOS tools. Present: plutil, codesign,
otool, and lipo. Missing: class-dump.

A read-only device inventory check during this pass reported:

    MiPhone  <DEVICE_UDID_14_6>  available (paired)

No device command, app launch, install, flash, restore, reboot, or firmware
operation was performed. MiPhone availability is not a test receipt.

