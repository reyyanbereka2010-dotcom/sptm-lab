/**
 * [INPUT]: depends on the hash-pinned 24A446 and 24B156 decompressed kernelcaches; depends on va_disasm.py register-level disassembly
 * [OUTPUT]: provides a scoped source-initialization and length-bound verdict for one paired 0x74-capped csel copyout residual
 * [POS]: host-only evidence receipt for the copyout residual ledger; it does not determine destination ownership, caller reachability, or kernel R/W
 */

# Copyout `csel` 0x74 recheck

Host-only, hash-pinned A446/B156 recheck for the paired residual whose
analyzer label was `csel x2, x8, x9, lo`. This receipt proves only the source
coordinate, source initialization, and selected-length bound.

## Pinned inputs

- 24A446 kernel SHA-256: `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71`
- 24B156 kernel SHA-256: `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4`
- Disassembler: `lab/kc/va_disasm.py` with the repository's Capstone environment
- Device activity: none

## 24A446

- Function: `0xfffffff00a52ec7c`
- Copyout callsite: `0xfffffff00a52f210`
- Copyout endpoint: `0xfffffff00a3ada3c`
- Source setup: `add x0, sp, #0x40` at `0xfffffff00a52f20c`
- Length formation:
  - `mov w9, #0x74` at `0xfffffff00a52f200`
  - `cmp x8, #0x74` at `0xfffffff00a52f204`
  - `csel x2, x8, x9, lo` at `0xfffffff00a52f208`
- The prologue initializes the complete source interval on every path:
  - `stp q0, q0, [sp, #0x40]`, `[sp, #0x60]`, and `[sp, #0x80]`
    cover `[sp+0x40, sp+0xa0)`.
  - `str q0, [x8, #0x60]` with `x8 = sp+0x40` covers
    `[sp+0xa0, sp+0xb0)`.
  - `str wzr, [sp, #0xb0]` covers `[sp+0xb0, sp+0xb4)`.
- The helper at `0xfffffff00a52ef90` also writes `sp+0xa4..sp+0xac`, but
  those bytes are already covered by the unconditional prologue stores.
- The earlier branch at `0xfffffff00a52edf4` can skip the helper without
  leaving any part of the selected source uninitialized.
- Initialized source size: `0x74` bytes.
- Maximum selected copy length: `0x74` bytes.
- Scoped verdict: `CLEAN_NEGATIVE_STACK_INITIALIZATION`.

The destination is loaded through the record at `x23 + 0x20`. Destination
ownership and the broader provider contract are not adjudicated here.

## 24B156

- Function: `0xfffffff00a570510`
- Copyout callsite: `0xfffffff00a570aa4`
- Copyout endpoint: `0xfffffff00a3ee690`
- Source setup: `add x0, sp, #0x40` at `0xfffffff00a570aa0`
- Length formation:
  - `mov w9, #0x74` at `0xfffffff00a570a94`
  - `cmp x8, #0x74` at `0xfffffff00a570a98`
  - `csel x2, x8, x9, lo` at `0xfffffff00a570a9c`
- The prologue initializes the complete source interval on every path:
  - `stp q0, q0, [sp, #0x40]`, `[sp, #0x60]`, and `[sp, #0x80]`
    cover `[sp+0x40, sp+0xa0)`.
  - `str q0, [x8, #0x60]` with `x8 = sp+0x40` covers
    `[sp+0xa0, sp+0xb0)`.
  - `str wzr, [sp, #0xb0]` covers `[sp+0xb0, sp+0xb4)`.
- The helper at `0xfffffff00a570824` also writes `sp+0xa4..sp+0xac`, but
  those bytes are already covered by the unconditional prologue stores.
- The earlier branch at `0xfffffff00a570688` can skip the helper without
  leaving any part of the selected source uninitialized.
- Initialized source size: `0x74` bytes.
- Maximum selected copy length: `0x74` bytes.
- Scoped verdict: `CLEAN_NEGATIVE_STACK_INITIALIZATION`.

The destination is loaded through the record at `x23 + 0x20`. Destination
ownership and the broader provider contract are not adjudicated here.

## Conclusion

Both possible copy lengths are fully covered by unconditional prologue stores.
This closes only the source-over-read and uninitialized-stack-disclosure
questions for this pair. It does not close destination provenance, caller
reachability, indirect-provider semantics, allocation capacity, lifetime, the
remaining residual rows, or arbitrary kernel R/W.

