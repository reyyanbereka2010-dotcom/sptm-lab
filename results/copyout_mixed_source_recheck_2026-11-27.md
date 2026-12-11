# Mixed-source copyout recheck — 24A446 versus 24B156

<!--
[INPUT]: the hash-pinned 24A446 and 24B156 kernelcaches, the pinned mixed
        copyout callsites, and the shared direct-branch ARM64 CFG helper.
[OUTPUT]: records source, destination-register, and length provenance for the
          two direct paths reaching the mixed-source copyout in each build.
[POS]: host-only evidence for one residual copyout family. It closes only the
       zero-entry stack-initialization subpath and keeps the alternate path
       OPEN. It does not establish a kernel leak, kernel R/W, or exploit.
-->

Date: 2026-11-27  
Mode: host-only static analysis; no device operation  
Machine result: `results/copyout_mixed_source_recheck_2026-11-27.json`  
Machine schema: `copyout-mixed-source-recheck-v1`

## 1. Scope

This recheck covers the paired copyout callsites:

| Build | Function | Copyout callsite | Copyout endpoint | SHA-256 |
|---|---:|---:|---:|---|
| 24A446 | `0xfffffff00a74c580` | `0xfffffff00a74c5fc` | `0xfffffff00a3ada3c` | `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71` |
| 24B156 | `0xfffffff00a78fbd0` | `0xfffffff00a78fc4c` | `0xfffffff00a3ee690` | `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4` |

The verifier uses the pinned function and callsite coordinates. It validates
the image hashes, disassembles the exact function prefix, verifies the
instruction markers, and runs the shared direct-branch CFG model. The CFG
finds two active path states reaching the requested call in each build. No
indirect branch or indirect call occurs before this callsite.

## 2. Path results

Let `E0`, `E1`, `E2`, and `E3` be the entry values of `x0`, `x1`, `x2`, and
`x3`.

| Build | Path condition | `x0` at copyout | `x1` at copyout | `x2` at copyout | Source result | Verdict |
|---|---|---|---|---|---|---|
| 24A446 | `E2 >= 8`, `E0 == 0` | `sp` | `E3` | `8` | `[sp, sp+8)` is initialized by `str xzr, [sp]` | Scoped clean negative for stack initialization |
| 24A446 | `E2 >= 8`, `E0 != 0`, `E2 >= E1` | `E0` | `E3` | `E1` | Entry source and length remain unresolved by this function | **OPEN** |
| 24B156 | `E2 >= 8`, `E0 == 0` | `sp` | `E3` | `8` | `[sp, sp+8)` is initialized by `str xzr, [sp]` | Scoped clean negative for stack initialization |
| 24B156 | `E2 >= 8`, `E0 != 0`, `E2 >= E1` | `E0` | `E3` | `E1` | Entry source and length remain unresolved by this function | **OPEN** |

The check `E2 >= E1` is only a relation between two entry values. It does not
prove that `E1` is below a constant or below a local allocation size. The
function also does not prove that `E0` is a kernel-owned source. Therefore the
complete row remains `OPEN`, even though the zero-entry stack subpath is
closed for the narrow initialization question.

## 3. Caller-side narrowing

The whole-image direct-branch scan found three callers per build. They all
belong to one larger dispatcher function.

| Build | Caller class | Source setup observed before the call | Remaining uncertainty |
|---|---|---|---|
| 24A446 | Internal-helper output | Zeroes two stack slots, calls `0xfffffff00a70dbb8`, then loads `x0` and `x1` from those slots | The helper’s returned source and length contract is not fully bounded here |
| 24A446 | Internal-helper output | Zeroes two stack slots, calls `0xfffffff00a7a62fc`, then loads the source and length-related value | The helper’s field-length bound and source ownership remain open |
| 24A446 | Authenticated callback output | Zeroes a stack slot, calls through `blraa`, loads an object, and derives the length from its `+4` field | Indirect target semantics and the field’s independent bound remain open |
| 24B156 | Internal-helper output | Zeroes two stack slots, calls `0xfffffff00a7e9dc8`, then loads the source and length-related value | The helper’s returned source and length contract is not fully bounded here |
| 24B156 | Authenticated callback output | Zeroes a stack slot, calls through `blraa`, loads an object, and derives the length from its `+4` field | Indirect target semantics and the field’s independent bound remain open |
| 24B156 | Zero-entry stack path | Sets `x0 = 0` before entering the mixed function | Covered by the stack-path negative above |

This caller trace narrows the residual. It does not convert helper output or
an authenticated callback result into a clean negative without proving the
callee contract and the field range. The exact marker instructions are stored
in the machine receipt.

## 4. Instruction evidence

The relevant instruction shapes are byte-equivalent after relocation in both
builds:

```text
str  xzr, [sp]
cmp  x2, #8
b.hs ...
cbz  x0, stack_path
cmp  x2, x1
b.hs alternate_path

stack_path:
mov  x0, sp
mov  w2, #8
...

alternate_path:
mov  x2, x1
mov  x1, x3

bl   copyout
```

The exact instruction records, addresses, and CFG summaries are in the JSON
receipt. The earlier `mov x0, sp` and stack-record call in the same function
belong to a different copyout callsite and are not applied to this row.

## 5. Security boundary

This result does not establish any of the following:

- caller reachability or entitlement requirements;
- validity or ownership of the destination in `E3`;
- a kernel disclosure;
- a kernel write;
- `kread`, `kwrite`, or arbitrary kernel R/W.

The next required evidence for the alternate path is caller-side provenance
for `E0` and `E1`. Until that evidence is obtained, the alternate path stays
open and is listed for later investigation. No device test is justified by
this function-local result alone.

## 6. Verification

- The verifier compiled successfully with `python3 -m py_compile`.
- Both pinned kernelcache hashes matched.
- Both direct CFGs reported six active blocks and two call states.
- Candidate count: `0`.
- MiPhone was not contacted.
- No install, launch, reboot, pairing, update, restore, or firmware flash was performed.

