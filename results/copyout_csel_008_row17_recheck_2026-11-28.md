/**
 * [INPUT]: depends on the hash-pinned 24A446 and 24B156 decompressed kernelcaches; depends on va_disasm.py register-level disassembly
 * [OUTPUT]: provides a scoped source-initialization and length-bound verdict for the paired 8-byte csel copyout residual at row 17
 * [POS]: host-only evidence receipt for the copyout residual ledger; it does not determine arbitrary destination control or kernel R/W
 */

# Copyout `csel` 8-byte row 17 recheck

Host-only, hash-pinned A446/B156 recheck for the paired residual at
`0xfffffff00a817b3c` / `0xfffffff00a85b734`. The receipt closes only the
source-over-read and uninitialized-stack questions.

## Pinned inputs

- 24A446 kernel SHA-256: `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71`
- 24B156 kernel SHA-256: `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4`
- Disassembler: `lab/kc/va_disasm.py`
- Device activity: none

## 24A446

- Function: `0xfffffff00a8178d8`
- Copyout callsite: `0xfffffff00a817b3c`
- Endpoint: `0xfffffff00a3ada3c`
- Source: `add x0, sp, #8` at `0xfffffff00a817b38`
- Entry initialization: `str xzr, [sp, #8]` at
  `0xfffffff00a817908`.
- Alternate producer: `copyin` receives `add x1, sp, #8` and `mov w2, #8`
  at `0xfffffff00a81790c..0xfffffff00a817914`; a failed return branches
  away before the later sink.
- Length: `mov w9, #8; cmp x8, #8; csel x2, x8, x9, lo`
  at `0xfffffff00a817b08..0xfffffff00a817b10`.
- Maximum selected length: `8` bytes.

## 24B156

- Function: `0xfffffff00a85b4d0`
- Copyout callsite: `0xfffffff00a85b734`
- Endpoint: `0xfffffff00a3ee690`
- Source: `add x0, sp, #8` at `0xfffffff00a85b730`
- Entry initialization: `str xzr, [sp, #8]` at
  `0xfffffff00a85b500`.
- Alternate producer: `copyin` receives `add x1, sp, #8` and `mov w2, #8`
  at `0xfffffff00a85b504..0xfffffff00a85b50c`; a failed return branches
  away before the later sink.
- Length: `mov w9, #8; cmp x8, #8; csel x2, x8, x9, lo`
  at `0xfffffff00a85b704..0xfffffff00a85b708`.
- Maximum selected length: `8` bytes.

## Verdict

Every path that reaches the copyout has either the unconditional entry zero
or a successful full-width 8-byte `copyin` at the source coordinate. The
selected length is no larger than eight bytes. The paired source-over-read and
uninitialized-stack-disclosure questions are therefore a **SCOPED CLEAN
NEGATIVE**.

The destination is loaded from the object record and is checked by the
copyout endpoint as a user destination. This receipt does not prove caller
provenance, application reachability, allocation capacity, lifetime, or
arbitrary kernel R/W.

