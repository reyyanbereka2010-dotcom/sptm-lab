/**
 * [INPUT]: depends on the hash-pinned 24A446 and 24B156 kernelcaches; depends on va_disasm.py and the csel residual ledger
 * [OUTPUT]: provides a paired row-7 source-initialization and selected-length verdict for the G5 copyout audit
 * [POS]: host-only scoped clean-negative receipt; it does not establish destination provenance, application reachability, or arbitrary kernel R/W
 */

# Copyout `csel` row 7 recheck

This report rechecks the paired residual at A446
`0xfffffff00a654624` and B156 `0xfffffff00a6973c8`. It covers only the
stack-source initialization, stack-coordinate stability, and selected-length
questions. It does not claim an arbitrary kernel read or write.

## Pinned inputs

- 24A446 kernel SHA-256: `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71`
- 24B156 kernel SHA-256: `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4`
- Disassembler: `lab/kc/va_disasm.py`
- Device activity: none

## A446 evidence

The containing function establishes its frame with `stp x28, x27,
[sp, #-0x60]!` followed by `sub sp, sp, #0x220` at
`0xfffffff00a653bc8`–`0xfffffff00a653be4`. No second stack-pointer
adjustment occurs before the row-7 sink.

The dispatch reaches this family only after an entry source initialization:

- the `w8 == 1` arm stores two zero vectors at
  `0xfffffff00a653c9c`, covering `sp+0x40` onward;
- the `w8 == 0` arm stores zero at `0xfffffff00a653d8c`, covering the
  four-byte row-7 source;
- all other values exit before this family.

The row-specific path also writes `sp+0x40` at
`0xfffffff00a65457c`, or writes a complete word at
`0xfffffff00a6545e4` when the optional list match succeeds. The sink forms
the source as `add x0, sp, #0x40` at `0xfffffff00a65461c` and calls the
copyout target at `0xfffffff00a654624`.

The selected length is formed by:

```text
ldr  x8, [x1, #0x18]
mov  w9, #4
cmp  x8, #4
csel x2, x8, x9, lo
```

Therefore the copied source length is bounded to `[0, 4]`. The zero-length
and null-source branches return before the copyout sink.

## B156 evidence

The corresponding function establishes the same frame with
`stp x28, x27, [sp, #-0x60]!` and `sub sp, sp, #0x220` at
`0xfffffff00a69696c`–`0xfffffff00a696988`. No second stack-pointer
adjustment occurs before the row-7 sink.

The `w8 == 1` entry arm stores two zero vectors at
`0xfffffff00a696a40`; the `w8 == 0` arm stores zero at
`0xfffffff00a696b30`. The row-specific path stores a complete word at
`0xfffffff00a697320` or `0xfffffff00a697388`. The sink forms
`add x0, sp, #0x40` at `0xfffffff00a6973c0` and calls the copyout target at
`0xfffffff00a6973c8`.

The B156 length sequence is structurally identical and also bounds the
source length to `[0, 4]`:

```text
ldr  x8, [x1, #0x18]
mov  w9, #4
cmp  x8, #4
csel x2, x8, x9, lo
```

## Verdict

This row is a **scoped clean negative** for uninitialized stack disclosure
and source over-read. Both builds initialize the source before the sink, keep
the source coordinate stable, and cap the selected length at four bytes.

Destination provenance, caller reachability, object lifetime, and the wider
copyout contract remain separate questions. This recheck provides no
arbitrary `kread`, arbitrary `kwrite`, or kernel-R/W evidence.

