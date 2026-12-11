# Switch-dispatch copyout recheck — 24A446 versus 24B156

<!--
[INPUT]: the hash-pinned 24A446 and 24B156 kernelcaches, the two former
        entry-to-call copyout rows, and the shared direct-branch ARM64 CFG
        helper.
[OUTPUT]: records the bounded jump-table dispatch, direct reachability of
          every handler, and the common stack-source initialization.
[POS]: host-only evidence for a scoped stack-source negative. It preserves
       destination and broader R/W questions as OPEN.
-->

Date: 2026-11-27  
Mode: host-only static analysis; no device operation  
Machine result: `results/copyout_switch_dispatch_recheck_2026-11-27.json`  
Machine schema: `copyout-switch-dispatch-recheck-v1`

## 1. Scope

This recheck covers the two former entry-to-call rows whose baseline direct
CFG stopped at an in-function `br x16`:

| Build | Function | Copyout callsite | Copyout endpoint | SHA-256 |
|---|---:|---:|---:|---|
| 24A446 | `0xfffffff00a754e5c` | `0xfffffff00a7551b0` | `0xfffffff00a3ada3c` | `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71` |
| 24B156 | `0xfffffff00a7984ac` | `0xfffffff00a798800` | `0xfffffff00a3ee690` | `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4` |

The verifier validates both image hashes, checks the exact selector guard and
switch/copyout instruction markers, reads the 16 signed table entries, and
models each handler with the direct-branch CFG. It adds the bounded switch
edges to an augmented local CFG for dominance checks. It does not follow an
arbitrary indirect target.

## 2. Dispatch result

The 16 signed table words are identical after relocation in both builds:

```text
0x0c, 0x190, 0xf8, 0x140, 0x88, 0x1b4, 0x20c, 0x16c,
0x254, 0xd4, 0x230, 0x60, 0xac, 0x1d8, 0x3c, 0x11c
```

The runtime selector is loaded from `[sp,#4]`, checked against `0xf` with an
unsigned `b.hi` guard, and then used as a zero-based table index. The table
address is reconstructed by `adrp` plus `add`, and the signed table offset is
loaded with `ldrsw` before being added to the local `adr` anchor. The verifier
checks that the reconstructed address equals the pinned table address.

Each entry target is inside the containing function prefix, is an actual
decoded instruction boundary, and is a basic-block boundary. All 16 handler
targets reach the requested copyout through direct branches in both builds.
The augmented CFG found no indirect branch or indirect call after dispatch and
before the requested call.
The independent CFG review counted 19 call-reaching paths per build after
the switch cases were added to the model.

## 3. Common source result

| Build | Stack initialization | Source at copyout | Length | Destination | Scoped verdict |
|---|---|---|---:|---|---|
| 24A446 | `str wzr, [sp, #8]` and `str xzr, [sp]` | `x0 = sp`, covering `[sp, sp+0x0c)` | `0x0c` | `x1 = [x19 + 8]` | **CLEAN NEGATIVE** for stack-source initialization |
| 24B156 | `str wzr, [sp, #8]` and `str xzr, [sp]` | `x0 = sp`, covering `[sp, sp+0x0c)` | `0x0c` | `x1 = [x19 + 8]` | **CLEAN NEGATIVE** for stack-source initialization |

The augmented CFG proves that the initializer block dominates every handler,
the source block, and the copyout block. No active path changes the stack
pointer after this initialization and before `mov x0,sp`. The final setup is
byte-equivalent after relocation:

```text
ldr  x1, [x19, #8]
mov  x0, sp
mov  w2, #0xc
bl   copyout
```

## 4. Security boundary

This receipt does not prove destination validity or ownership. It does not
prove the behavior of the copyout callee, disclosure, a kernel write, or
arbitrary kernel R/W. The complete rows remain:

```text
scope_verdict: CLEAN_NEGATIVE_STACK_INITIALIZATION
row_verdict: OPEN_BROADER_R_W_SCOPE
candidate_count: 0
```

The next evidence required for these rows is destination provenance and the
caller contract for `[x19 + 8]`. The bounded dispatch itself does not justify
a device test.

## 5. Verification

- `python3 -m py_compile copyout_switch_dispatch_recheck.py` passed.
- Both pinned kernelcache hashes matched.
- The runtime selector guard restricted the table index to `0..15` in both
  builds.
- All 16 table targets stayed inside the containing function prefix for both
  builds.
- All 16 table targets were decoded instruction and basic-block boundaries.
- All 16 handlers reached the target through direct control flow.
- The initializer block dominated every handler, the source block, and the
  copyout block; no post-initialization stack-pointer change was present on
  active paths.
- Candidate count: `0`.
- MiPhone was not contacted.
- No install, launch, reboot, pairing, update, restore, or firmware flash was
  performed.

