/**
 * [INPUT]: depends on the hash-pinned 24A446 and 24B156 decompressed kernelcaches; depends on va_disasm.py register-level disassembly
 * [OUTPUT]: provides a scoped source-initialization and length-bound verdict for the paired 4-byte csel copyout residual at row 10
 * [POS]: host-only evidence receipt for the copyout residual ledger; it does not determine arbitrary destination control or kernel R/W
 */

# Copyout `csel` 4-byte row 10 recheck

Host-only, hash-pinned A446/B156 recheck for the paired residual at
`0xfffffff00a698078` / `0xfffffff00a6dab64`. The receipt closes only the
source-over-read and uninitialized-stack questions.

## Pinned inputs

- 24A446 kernel SHA-256: `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71`
- 24B156 kernel SHA-256: `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4`
- Disassembler: `lab/kc/va_disasm.py`
- Device activity: none

## 24A446

- Function: `0xfffffff00a697f90`
- Copyout callsite: `0xfffffff00a698078`
- Endpoint: `0xfffffff00a3ada3c`
- Source: `add x0, sp, #0xc` at `0xfffffff00a698070`
- Length: `mov w9, #4; cmp x8, #4; csel x2, x8, x9, lo`
  at `0xfffffff00a698040..0xfffffff00a698048`
- Entry initialization: `str wzr, [sp, #0xc]` at
  `0xfffffff00a697fc8`.
- Copyout-path write: `str w9, [sp, #0xc]` at
  `0xfffffff00a69803c`, immediately before the length formation.
- Maximum selected length: `4` bytes.

## 24B156

- Function: `0xfffffff00a6daa7c`
- Copyout callsite: `0xfffffff00a6dab64`
- Endpoint: `0xfffffff00a3ee690`
- Source: `add x0, sp, #0xc` at `0xfffffff00a6dab5c`
- Length: `mov w9, #4; cmp x8, #4; csel x2, x8, x9, lo`
  at `0xfffffff00a6dab2c..0xfffffff00a6dab34`
- Entry initialization: `str wzr, [sp, #0xc]` at
  `0xfffffff00a6daab4`.
- Copyout-path write: `str w9, [sp, #0xc]` at
  `0xfffffff00a6dab28`, immediately before the length formation.
- Maximum selected length: `4` bytes.

## Verdict

The source coordinate stays at the current stack pointer after the fixed
`0x30`-byte prologue. The source is zeroed at entry, and the path that reaches
the copyout writes a complete 32-bit value before selecting a length no larger
than 4 bytes. The paired source-over-read and uninitialized-stack-disclosure
questions are therefore a **SCOPED CLEAN NEGATIVE**.

The destination is loaded from the record at `x1 + 0x10` and is subsequently
checked by the copyout endpoint as a user destination. This receipt does not
prove caller provenance, application reachability, allocation capacity,
lifetime, or arbitrary kernel R/W.

