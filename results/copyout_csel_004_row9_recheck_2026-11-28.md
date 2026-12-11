/**
 * [INPUT]: depends on the hash-pinned 24A446 and 24B156 kernelcaches; depends on va_disasm.py and the csel residual ledger
 * [OUTPUT]: provides a paired row-9 source-initialization, reachability, and selected-length verdict for the G5 copyout audit
 * [POS]: host-only scoped clean-negative receipt; it does not establish destination provenance, application reachability, or arbitrary kernel R/W
 */

# Copyout `csel` row 9 recheck

This report rechecks the paired residual at A446
`0xfffffff00a695f94` and B156 `0xfffffff00a6d8a80`. It covers the apparent
source-initialization bypass, stack-coordinate stability, and selected-length
questions. It does not claim an arbitrary kernel read or write.

## Pinned inputs

- 24A446 kernel SHA-256: `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71`
- 24B156 kernel SHA-256: `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4`
- Disassembler: `lab/kc/va_disasm.py`
- Device activity: none

## A446 evidence

The sink uses `add x0, sp, #0x3c` at `0xfffffff00a695f90` and calls the
copyout target at `0xfffffff00a695f94`. The preceding length sequence is:

```text
ldr  x8, [x20, #0x18]
mov  w9, #4
cmp  x8, #4
csel x2, x8, x9, lo
```

The selected length is therefore bounded to `[0, 4]`. The zero-length and
null-source branches return before the copyout sink.

The normal dispatch arms define `w8` and converge at
`0xfffffff00a695f54`, which stores the complete 32-bit value to
`[sp, #0x3c]`. The only apparent path that enters the sink block at
`0xfffffff00a695f58` without that store is the `b.ne` at
`0xfffffff00a695cec`.

That branch is unreachable in the containing dispatch. The only predecessor
to the switch at `0xfffffff00a695c54` is the `w22 == 0x25e1` arm at
`0xfffffff00a695bec`–`0xfffffff00a695c08`. The block at
`0xfffffff00a695ce4` repeats `mov w8, #0x25e1` and tests the same value, so
its `b.ne` cannot be taken on this path. All reachable paths to the sink
therefore pass through the store at `0xfffffff00a695f54`.

No second stack-pointer adjustment occurs between the source store and the
sink. The source coordinate remains `sp+0x3c`.

## B156 evidence

The B156 sink uses `add x0, sp, #0x3c` at `0xfffffff00a6d8a7c` and calls
the copyout target at `0xfffffff00a6d8a80`. Its length sequence is
structurally identical:

```text
ldr  x8, [x20, #0x18]
mov  w9, #4
cmp  x8, #4
csel x2, x8, x9, lo
```

The normal dispatch arms converge at `0xfffffff00a6d8a40`, which stores a
complete 32-bit value to `[sp, #0x3c]`. The only apparent bypass is the
`b.ne` at `0xfffffff00a6d87d8` into `0xfffffff00a6d8a44`.

That branch is unreachable in the containing dispatch. The switch is entered
only from the `w22 == 0x25e1` arm at `0xfffffff00a6d86d4`–
`0xfffffff00a6d86f4`; the repeated comparison at
`0xfffffff00a6d87d0` therefore makes its `b.ne` false. All reachable paths
to the sink pass through `0xfffffff00a6d8a40`.

No second stack-pointer adjustment occurs between the source store and the
sink. The source coordinate remains `sp+0x3c`.

## Verdict

This row is a **scoped clean negative** for uninitialized stack disclosure
and source over-read. The apparent bypass is dead under the preceding
selector guard in both builds. Reachable paths store a complete 32-bit source
value, and the selected length is capped at four bytes.

Destination provenance, caller reachability, object lifetime, and the wider
copyout contract remain separate questions. This recheck provides no
arbitrary `kread`, arbitrary `kwrite`, or kernel-R/W evidence.

