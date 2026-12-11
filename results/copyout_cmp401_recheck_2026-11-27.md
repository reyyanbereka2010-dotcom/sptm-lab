<!--
[INPUT]: hash-pinned 24A446 and 24B156 kernelcaches and the generated
        copyout residual row for the `cmp w2, #0x401` length shape.
[OUTPUT]: records source initialization and length-bound evidence for one
          A446/B156 copyout residual pair.
[POS]: host-only scoped clean-negative receipt. It does not close the
       aggregate residual ledger or claim a kernel read/write primitive.
-->

# Copyout `cmp w2, #0x401` recheck — 2026-11-27

Date: 2026-11-27  
Scope: host-only static analysis of iOS 27.0.1 `24A446` and iOS 27.2.1
`24B156`. No MiPhone I/O, installation, recovery, firmware operation, or
trigger construction was performed.

## Reviewed pair

| Build | Function start | Copyout site | Source | Length guard |
|---|---:|---:|---:|---|
| 24A446 | `0xfffffff00a38b008` | `0xfffffff00a38b534` | `sp + 0x90` | `w2 < 0x401` |
| 24B156 | `0xfffffff00a3cbb90` | `0xfffffff00a3cc0bc` | `sp + 0x90` | `w2 < 0x401` |

The pair is the `undecidable-length` residual represented by
`len_desc: cmp w2, #0x401` in the generated residual ledger.

## Evidence

Both builds perform the same three relevant operations:

1. The source address is formed as `sp + 0x90`.
2. A zero-fill helper receives that source and the fixed size `0x400` before
   the copyout call.
3. The copy length is loaded from the internal stack slot at `sp + 0x88`,
   compared against `0x401`, and the copyout branch is taken only when the
   unsigned length is below `0x401`.

The copyout call then receives the same source coordinate:

| Build | Zero-fill setup | Length check | Copyout setup |
|---|---|---|---|
| 24A446 | `0xfffffff00a38b3cc`–`0xfffffff00a38b3d4` | `0xfffffff00a38b510`–`0xfffffff00a38b51c` | `0xfffffff00a38b530`–`0xfffffff00a38b534` |
| 24B156 | `0xfffffff00a3cbf54`–`0xfffffff00a3cbf5c` | `0xfffffff00a3cc098`–`0xfffffff00a3cc0a4` | `0xfffffff00a3cc0b8`–`0xfffffff00a3cc0bc` |

Therefore the maximum copy length on the normal path is `0x400`, and the
complete source interval is initialized before use. The intervening code does
not move the stack frame or change the source coordinate.

## Verdict

| Question | Result |
|---|---|
| Is the source initialized for the maximum accepted length? | **CLEAN_NEGATIVE** |
| Can this exact guard admit more than the initialized `0x400` bytes? | **CLEAN_NEGATIVE** |
| Does this receipt prove the caller's source, destination, or reachability contract? | **No; outside scope** |
| Does this receipt demonstrate arbitrary kernel read/write? | **No** |
| Status of other residual rows | **OPEN** |

This pair is a **scoped clean negative** for the uninitialized-source and
source-over-read predicates. The generated residual JSON and its aggregate
counts remain unchanged because this receipt supplements, rather than
rewrites, the coverage gate.

## Verification boundary

- The pinned input validation passed for the 24A446 and 24B156 artifacts.
- The required iOS tooling check passed with `otool` available; optional
  `class-dump` remains absent.
- MiPhone was not modified or used for this recheck.

