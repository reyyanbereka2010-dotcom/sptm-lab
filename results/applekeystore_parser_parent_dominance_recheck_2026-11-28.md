<!--
[INPUT]: hash-pinned 24A446 and 24B156 kernelcaches, the existing
        AppleSEPKeyStore parser reports, and direct-branch CFG results for
        the two parser-parent families.
[OUTPUT]: a scoped dominance and source-field disposition for the six
          parser calls in each reviewed parent function.
[POS]: host-only follow-up to the AppleSEPKeyStore parser lead. It closes
       only the reviewed parent-path validation-dominance question and does
       not close the parser's complete source, capacity, lifetime, or reachability contract.
-->

# AppleSEPKeyStore parser-parent dominance recheck — 2026-11-28

Date: 2026-11-28
Scope: host-only static analysis of iOS 27.0.1 `24A446` and iOS 27.2.1
`24B156`. No MiPhone I/O, installation, recovery, firmware operation, or
trigger construction was performed.

## Build pins

| Build | Kernel SHA-256 | Parent function | Parser |
|---|---|---:|---:|
| 24A446 | `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71` | `0xfffffff00a7a8bc4` | `0xfffffff00a7a5fcc` |
| 24B156 | `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4` | `0xfffffff00a7ec698` | `0xfffffff00a7e9a98` |

## Dominance result

The parent calls its record-initialization helper before any of the parser
calls in the same parent function. The direct-branch CFG and dominator pass
found that the preparation call dominates every parser call in both builds.

| Build | Preparation call | Parser calls dominated | Result |
|---|---:|---:|---|
| 24A446 | `0xfffffff00a7a8c54` → `0xfffffff00a7a839c` | `0xfffffff00a7a8f34`, `0xfffffff00a7a8f7c`, `0xfffffff00a7a8fbc`, `0xfffffff00a7a8ffc`, `0xfffffff00a7a903c`, `0xfffffff00a7a907c` | **6/6** |
| 24B156 | `0xfffffff00a7ec728` → `0xfffffff00a7ebe70` | `0xfffffff00a7eca08`, `0xfffffff00a7eca50`, `0xfffffff00a7eca90`, `0xfffffff00a7ecad0`, `0xfffffff00a7ecb10`, `0xfffffff00a7ecb50` | **6/6** |

The preparation helper stores the caller-supplied length and the loaded source
pointer into the local record, then calls the build-local format validator.
The parent continues only when that helper returns success. The corrected
B156 preparation address is `0xfffffff00a7ec728`; the later transform-helper
call at `0xfffffff00a7ec758` is not the validation call.

## Source-field stability

The reviewed transform helper reads the record's source and length fields at
the start of its parsing loop. The direct instruction review found no later
store to those two record offsets before the parent parser calls. This is a
scoped direct-store negative. Indirect callbacks and object methods are not
treated as proven side-effect-free.

The validator itself checks the outer format length before its format-specific
walk. For the `C00C` form, it checks the decoded count against the available
record span. This receipt does not claim that every other parser caller uses
the same helper, that every indirect call preserves the fields, or that the
backing allocation remains live for every caller.

## Disposition

| Question | Result |
|---|---|
| Does the reviewed parent preparation call dominate its parser calls? | **Yes: 6/6 in each build.** |
| Is a direct post-validation overwrite of the two record fields present? | **No direct overwrite found in the reviewed transform path.** |
| Does this close the complete AppleSEPKeyStore parser lead? | **No.** Other callers, indirect dispatch, source capacity, ownership, lifetime, and full table-span coverage remain separate questions. |
| Does this demonstrate disclosure, arbitrary kernel read, or arbitrary kernel write? | **No.** |

**Verdict: scoped clean negative for validation dominance and direct source/length
field overwrite in the two reviewed parent functions.** Preserve the broader
AppleSEPKeyStore parser item as **OPEN** until the remaining source-capacity,
lifetime, indirect-dispatch, and caller-influence questions are resolved.

## Verification

- Direct-branch CFG: repository `lab/kc/arm64_cfg.py` with Capstone.
- Address extraction: repository `lab/kc/va_disasm.py` and exact
  `LC_FUNCTION_STARTS` attribution.
- iOS tooling check: 21/66 known tools present and 4/5 iOS tools present.
- `sh ../lab/verify_inputs.sh` passed for the pinned inputs.
- MiPhone was not accessed beyond the separate read-only connectivity check.

