/**
 * [INPUT]: depends on the hash-pinned 24A446 and 24B156 decompressed kernelcaches; depends on va_disasm.py register-level disassembly
 * [OUTPUT]: provides a scoped source-initialization and length-bound verdict for the paired 4-byte csel copyout residual at row 15
 * [POS]: host-only evidence receipt for the copyout residual ledger; it does not determine arbitrary destination control or kernel R/W
 */

# Copyout `csel` 4-byte row 15 recheck

Host-only, hash-pinned A446/B156 recheck for the paired residual at
`0xfffffff00a7d7794` / `0xfffffff00a81b2f4`. The receipt closes only the
source-over-read and uninitialized-stack questions.

## Pinned inputs

- 24A446 kernel SHA-256: `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71`
- 24B156 kernel SHA-256: `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4`
- Disassembler: `lab/kc/va_disasm.py`
- Device activity: none

## 24A446

- Function: `0xfffffff00a7d74c8`
- Copyout callsite: `0xfffffff00a7d7794`
- Endpoint: `0xfffffff00a3ada3c`
- Source: `add x0, sp, #0x20` at `0xfffffff00a7d778c`
- Source write: `ldr w8, [x19, #0x344]` followed by
  `str w8, [sp, #0x20]` at `0xfffffff00a7d7728..0xfffffff00a7d772c`
- Length: `mov w9, #4; cmp x8, #4; csel x2, x8, x9, lo`
  at `0xfffffff00a7d7758..0xfffffff00a7d7764`
- Maximum selected length: `4` bytes.

## 24B156

- Function: `0xfffffff00a81b028`
- Copyout callsite: `0xfffffff00a81b2f4`
- Endpoint: `0xfffffff00a3ee690`
- Source: `add x0, sp, #0x20` at `0xfffffff00a81b2ec`
- Source write: `ldr w8, [x19, #0x344]` followed by
  `str w8, [sp, #0x20]` at `0xfffffff00a81b28c..0xfffffff00a81b290`
- Length: `mov w9, #4; cmp x8, #4; csel x2, x8, x9, lo`
  at `0xfffffff00a81b2b8..0xfffffff00a81b2c4`
- Maximum selected length: `4` bytes.

## Verdict

On the path to each copyout, the complete 32-bit source value is written to
the current stack coordinate immediately before the length selection. The
selected length is no larger than four bytes. The paired source-over-read and
uninitialized-stack-disclosure questions are therefore a **SCOPED CLEAN
NEGATIVE**.

The destination is loaded from the record at `x1 + 0x10` and is subsequently
checked by the copyout endpoint as a user destination. This receipt does not
prove caller provenance, application reachability, allocation capacity,
lifetime, or arbitrary kernel R/W.

