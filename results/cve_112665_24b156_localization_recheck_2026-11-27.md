# CVE-2026-112665 — 24B156 localization recheck

<!--
[INPUT]: pinned 24A446 and 24B156 arm64e kernelcaches, the A446-to-B119
         leak-fix search, the A446-to-B119 app-openable kext localization pass,
         the B119-to-B156 functional-code comparison, and the IOHID 112515
         report.
[OUTPUT]: records the bounded 112665 localization result for the current
          24B156 target and keeps the unresolved advisory-to-function mapping
          separate from the AppleKeyStore and IOHID findings.
[POS]: current CVE-2026-112665 evidence record for the kern-rw campaign. It
       classifies only observed fix shapes and output paths. It does not build
       an exploit or claim a kernel read/write primitive.
-->

Date: 2026-11-27  
Target: iPhone14,6, iOS 27.2.1 build 24B156  
Baseline: iOS 27.0.1 build 24A446  
Mode: host-only static review; no MiPhone I/O

## 1. Pinned artifacts

| Build | Artifact | SHA-256 |
|---|---|---|
| 24A446 | lab/kc/kernel-24A446.decompressed | 786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71 |
| 24B156 | .analysis/27.2.1_24B156/kernel-24B156.decompressed | 7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4 |

The 24B156 image is the locally verified IPSW extraction. No image was
installed, restored, updated, or flashed.

## 2. Evidence

### 2.1 Leak-fix heuristic

The A446-to-B119 fileset delta was screened for newly added zero stores into
frame-relative locals, a common shape for fixing uninitialized stack
disclosure. One apparent AppleH11ANEInterface match was rejected because the
paired functions were unrelated:

- A side: 85 instructions and an object/PAC initializer.
- B side: 1,273 instructions with a large stack frame.
- Structural similarity: 0.05.

The ten apparent zero stores belonged to the B-side function's own frame.
The heuristic produced zero genuine candidates. This excludes only that
specific fix shape. It does not prove that 112665 is absent.

### 2.2 App-openable kext localization

The A446-to-B119 app-openable-family pass found one wording-compatible state
change in AppleSEPKeyStore:

- A: 0xfffffff00917dd98
- B119: 0xfffffff0091b7010
- field: [x21+0x50]
- accepted states changed from {0,1} to {0,1,2}

The state change has no observed copyout, copyoutstr, or data-return path.
Its callers and state accessors remain unchanged. It does not accept a
caller-selected kernel address.

The verified B119-to-B156 comparison found byte-identical functional code for
the relevant kext and for the stripped core-kernel __text section. Therefore
this is not a B156-only fix.

### 2.3 IOHID separation

The IOHID caps-table pair adds count and null checks in the newer build. The
existing receipt assigns that pair to the CVE-2026-112515 family. It records an
internal object read, not a user-visible kernel-layout disclosure, and does not
show a kernel pointer leak or arbitrary read/write.

It must remain separate from 112665.

### 2.4 Core-kernel output scan

An explicit A446-to-B156 alignment produced 464 changed or inserted function
rows, including 394 replacement pairs and 70 B156-only insertion rows. A
conservative stack-source scan found zero candidates on A446 and 35
conservative candidates on B156.

Those 35 B156 rows are not clean positives. The scanner's function-start
database does not agree with the aligner's function-start database, so none of
the rows can yet be tied to a verified changed A446-to-B156 function pair.
The scan therefore does not prove a disclosure and does not prove that the
rows are B156-only.

The direct copyout topology also did not produce a new caller-selected kernel
source. The changed-count exception is the existing csops refactor, which is
not by itself evidence for 112665.

### 2.5 Reproducible B156 scan and tooling defect

The checked-in stack scanner was rerun with the measured B156 copyout target
0xfffffff00a3ee690. The run found:

- 548 copyout callsites;
- 290 stack-source sites;
- 249 constant-length sites;
- 159 sites fully initialized by direct stores;
- 17 sites covered by a helper call receiving a stack pointer;
- 73 sites skipped because the stack pointer moved inside the function;
- 41 sites with undecidable or nonconstant lengths;
- 0 remaining candidate rows.

The 159 directly initialized sites and 17 conservative call-covered sites are
clean negatives for the scanner's covered rule. The 73 skipped sites and 41
undecidable-length sites remain OPEN.

The historical 35-row B156 result is not backed by a canonical candidate
artifact and was not reproduced by the checked-in scanner. Two tooling defects
explain why it cannot be used as a closure:

1. alloc_undersize.py caches LC_FUNCTION_STARTS by kext name only. The
   24A446 and 24B156 com.apple.kernel images contain 20,878 and 20,903
   function-start entries. Processing one image and then the other reuses the
   first image's list.
2. stack_leak.py hard-codes the 24A446 copyout address. The B156 copyout
   target is different, so an unmodified B156 run finds zero sites. With the
   measured B156 target, the checked-in scan finds 548 sites and zero
   candidates.

This is a tooling-integrity finding, not a kernel vulnerability claim. The
35 historical rows remain OPEN until a canonical, artifact-keyed scan resolves
them to verified A446-to-B156 function pairs.

## 3. Verdicts

| Scope | Verdict | Boundary |
|---|---|---|
| CVE-2026-112665 overall | OPEN | The advisory-to-function mapping is not proven. |
| Stack-zeroing disclosure-fix shape | CLEAN_NEGATIVE | No genuine candidate was found by this heuristic. Other fix shapes are outside it. |
| Historical 35-row B156 stack-output result | OPEN | The rows are not reproducible from a canonical candidate artifact and cannot be assigned verified A446-to-B156 pairs. |
| Reproducible B156 scanner covered rule | CLEAN_NEGATIVE | With the correct B156 copyout target, 0 candidate rows remain among the directly initialized and conservative call-covered sites. |
| B156 skipped or undecidable coverage | OPEN | 73 sites were skipped after stack-pointer movement and 41 sites had undecidable or nonconstant lengths. |
| AppleSEPKeyStore state-switch row | EXAMINED_NOT_PRIMITIVE | The state change is real, but no user-visible disclosure path was found. |
| AppleSEPKeyStore output path in the inspected row | CLEAN_NEGATIVE | No copyout path, caller-selected address, or arbitrary read was observed. |
| B156-specific 112665 fix in reviewed functional code | CLEAN_NEGATIVE | The relevant B119 and B156 functional code is identical. |
| IOHID caps-table pair | SEPARATE | Keep under CVE-2026-112515, not 112665. |

The campaign therefore has no clean positive for CVE-2026-112665 and no
evidence that this CVE supplies the missing arbitrary kernel read/write
backend.

## 4. Remaining open scope

1. The stripped com.apple.kernel prevents direct CVE-to-function attribution.
2. The heuristic does not cover non-frame locals, str xzr, paired clears,
   memset-like initialization, missed function matches, or fixes inside the
   core kernel. The historical 35-row B156 result is not canonical. The
   reproducible scanner still leaves 73 moved-stack sites and 41
   undecidable-length sites open.
3. AppleSEPKeyStore blob-consuming selectors have a separate open descriptor
   and downstream-parser scope. The outer pointer/length boundary is recorded
   in applekeystore_blob_selectors_24b156_recheck_2026-11-27.md.
4. A matching arm64e XNU source tree, symbolized kernel, or authoritative
   advisory localization is required to turn the remaining OPEN status into a
   clean negative or clean positive.

No device test is justified by this result. A device receipt would not resolve
the missing advisory-to-function mapping without a safe, build-specific
observable. No exploit construction or escalation chain was performed.

## 5. Tooling and integrity

The pre-review and post-review checker is:

    /Users/USER/.codex/plugins/cache/claude-cowork/reverse-engineering/2.2.3/skills/reverse-engineering/scripts/check_tools.py --task ios

The recorded pre-review result was exit 0, with 21/66 known tools present
and 4/5 iOS tools present:

- present: plutil, codesign, otool, lipo
- missing: class-dump

No tool was installed. The post-review result was also exit 0, with 21/66
known tools present and 4/5 iOS tools present. The tool set was unchanged.
The scan also exposed the artifact-keying and B156-target issues described in
section 2.5; no repository code was changed to alter those tools in this pass.

