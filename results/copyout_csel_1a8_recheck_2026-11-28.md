/**
 * [INPUT]: depends on the hash-pinned 24A446 and 24B156 decompressed kernelcaches; depends on va_disasm.py register-level disassembly
 * [OUTPUT]: provides a scoped source-initialization and length-bound verdict for one paired csel copyout residual
 * [POS]: host-only evidence receipt for the copyout residual ledger; it does not determine destination ownership, caller reachability, or kernel R/W
 */

# Copyout `csel` 0x1a8 recheck

Host-only, hash-pinned A446/B156 recheck for the paired residual whose
analyzer label was `csel w2, w8, w9, lo`. This receipt proves only the source
coordinate, source initialization, and selected-length bound.

## Pinned inputs

- 24A446 kernel SHA-256: `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71`
- 24B156 kernel SHA-256: `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4`
- Disassembler: `lab/kc/va_disasm.py` with the repository's Capstone environment
- Device activity: none

## 24A446

- Function: `0xfffffff00a65265c`
- Copyout callsite: `0xfffffff00a652f74`
- Copyout endpoint: `0xfffffff00a3ada3c`
- Source setup: `add x0, sp, #0x30` at `0xfffffff00a652f6c`
- Length formation:
  - `mov w9, #0x1a8` at `0xfffffff00a652f5c`
  - `cmp w8, #0x1a8` at `0xfffffff00a652f60`
  - `csel w2, w8, w9, lo` at `0xfffffff00a652f64`
- Dominating initialization: the `w1 == -1` path enters at
  `0xfffffff00a6527dc` and zeroes the contiguous interval
  `[sp+0x30, sp+0x1d8)`:
  - `stp q0, q0, [sp, #0x1b0]` covers `[sp+0x1b0, sp+0x1d0)`.
  - `str xzr, [sp, #0x1d0]` covers `[sp+0x1d0, sp+0x1d8)`.
  - The preceding `stp q0, q0` stores cover the interval from
    `[sp+0x30, sp+0x1b0)`.
- Initialized source size: `0x1a8` bytes.
- Maximum selected copy length: `0x1a8` bytes.
- Scoped verdict: `CLEAN_NEGATIVE_STACK_INITIALIZATION`.

The destination is loaded through `x19` at the callsite. Destination ownership
and the broader provider contract are not adjudicated here.

## 24B156

- Function: `0xfffffff00a695400`
- Copyout callsite: `0xfffffff00a695d18`
- Copyout endpoint: `0xfffffff00a3ee690`
- Source setup: `add x0, sp, #0x30` at `0xfffffff00a695d10`
- Length formation:
  - `mov w9, #0x1a8` at `0xfffffff00a695d00`
  - `cmp w8, #0x1a8` at `0xfffffff00a695d04`
  - `csel w2, w8, w9, lo` at `0xfffffff00a695d08`
- Dominating initialization: the `w1 == -1` path enters at
  `0xfffffff00a695580` and zeroes the contiguous interval
  `[sp+0x30, sp+0x1d8)`:
  - `stp q0, q0, [sp, #0x1b0]` covers `[sp+0x1b0, sp+0x1d0)`.
  - `str xzr, [sp, #0x1d0]` covers `[sp+0x1d0, sp+0x1d8)`.
  - The preceding `stp q0, q0` stores cover the interval from
    `[sp+0x30, sp+0x1b0)`.
- Initialized source size: `0x1a8` bytes.
- Maximum selected copy length: `0x1a8` bytes.
- Scoped verdict: `CLEAN_NEGATIVE_STACK_INITIALIZATION`.

The destination is loaded through `x19` at the callsite. Destination ownership
and the broader provider contract are not adjudicated here.

## Conclusion

The apparent 0x1a8 stack over-read is false. In both builds, the same path
zeroes exactly the maximum number of bytes that the `csel` can select. This
closes only the source-over-read and uninitialized-stack-disclosure questions
for this pair. It does not close destination provenance, caller reachability,
indirect-provider semantics, allocation capacity, lifetime, the remaining
residual rows, or arbitrary kernel R/W.

