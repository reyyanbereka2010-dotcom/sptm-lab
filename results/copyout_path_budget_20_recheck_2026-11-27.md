# Path-budget copyout recheck — 24A446 versus 24B156

<!--
[INPUT]: the hash-pinned 24A446 and 24B156 kernelcaches, the two residual
        copyout callsites, and the shared direct-branch ARM64 CFG helper.
[OUTPUT]: records the dominating stack initialization and finite length range
          for the former path-budget/unknown-source rows.
[POS]: host-only evidence for a scoped stack-source negative. It preserves
       destination and broader R/W questions as OPEN.
-->

Date: 2026-11-27  
Mode: host-only static analysis; no device operation  
Machine result: `results/copyout_path_budget_20_recheck_2026-11-27.json`  
Machine schema: `copyout-path-budget-20-recheck-v1`

## 1. Scope

This recheck covers the paired former path-budget/unknown-source rows:

| Build | Function | Copyout callsite | Copyout endpoint | SHA-256 |
|---|---:|---:|---:|---|
| 24A446 | `0xfffffff00a834cbc` | `0xfffffff00a835004` | `0xfffffff00a3ada3c` | `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71` |
| 24B156 | `0xfffffff00a878aec` | `0xfffffff00a878e34` | `0xfffffff00a3ee690` | `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4` |

The verifier validates both image hashes, checks the exact instruction
markers, and runs the direct-branch CFG. Each build has 211 instructions
through the call, 53 active CFG blocks, direct call reachability, and no
indirect transfer before the requested call.

## 2. Source and length result

| Build | Source | Length | Destination register | Source initialization | Scoped verdict |
|---|---|---|---|---|---|
| 24A446 | `x0 = sp` | `1..0x20` | `x1 = [x19 + 0x10]` | `stp q0, q0, [sp]` covers `[sp, sp+0x20)` and dominates the call | **CLEAN NEGATIVE** for stack-source initialization |
| 24B156 | `x0 = sp` | `1..0x20` | `x1 = [x19 + 0x10]` | `stp q0, q0, [sp]` covers `[sp, sp+0x20)` and dominates the call | **CLEAN NEGATIVE** for stack-source initialization |

The length is selected by:

```text
ldr  x8, [x19, #0x18]
mov  w9, #0x20
cmp  x8, #0x20
csel x2, x8, x9, lo
```

The target call is reached only after the zero-value branch is excluded, so
the selected length is at least one byte and at most `0x20` bytes. The source
range is exactly 32 bytes. Additional stores at stack offset `0x10` remain
inside that already initialized range.

## 3. Why the previous analyzer stayed OPEN

The older path-state model did not combine the finite `csel` semantics with
the preceding unsigned comparison. It also treated dynamic-base stores as
unmodeled even though the dominating initializer already covers the complete
source range. The bounded recheck resolves those two analyzer limitations for
the narrow source and length question.

## 4. Security boundary

This is not a global clean negative for the whole copyout function. The
destination is loaded from `[x19 + 0x10]`, and this receipt does not adjudicate
its validity or ownership. The receipt also does not establish callee
behavior, a kernel disclosure, a kernel write, or arbitrary kernel R/W.

The row is therefore recorded as:

```text
scope_verdict: CLEAN_NEGATIVE_STACK_INITIALIZATION
row_verdict: OPEN_BROADER_R_W_SCOPE
candidate_count: 0
```

## 5. Verification

- `python3 -m py_compile` passed for the verifier.
- Both pinned kernelcache hashes matched.
- Both direct CFGs reached the target through direct control flow.
- No indirect branch or indirect call appeared before the target.
- Candidate count: `0`.
- MiPhone was not contacted.
- No install, launch, reboot, pairing, update, restore, or firmware flash was performed.

