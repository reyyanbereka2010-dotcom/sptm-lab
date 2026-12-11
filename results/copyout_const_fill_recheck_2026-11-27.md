# Copyout fixed-constant source recheck

Host-only, hash-pinned recheck for the paired fixed-constant source rows.

## Boundary

This receipt proves only that the exact 0x20-byte stack source is filled from a fixed `com.apple.kernel.__const` record before copyout. It does not prove or test a kernel leak, kernel read, kernel write, caller reachability, or an exploit primitive.

- Schema: `copyout-const-fill-recheck-v1`
- 24A446 kernel SHA-256: `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71`
- 24B156 kernel SHA-256: `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4`

## 24A446

- Copyout callsite: `0xfffffff00a38bef4`
- Constant source: `0xfffffff0070119b8`
- Constant region: `['com.apple.kernel', '__const']`
- Fill: `ldp q0, q1, [x8]` then `stp q0, q1, [sp]`
- Source setup: `mov x0, sp`
- Length setup: `mov w2, #0x20`
- CFG dominance: `True`
- Missing intervals: `[]`
- Scoped verdict: `CLEAN_NEGATIVE_STATIC_CONSTANT_SOURCE`
- Broader review: `OPEN`

## 24B156

- Copyout callsite: `0xfffffff00a3ccab8`
- Constant source: `0xfffffff0070119c8`
- Constant region: `['com.apple.kernel', '__const']`
- Fill: `ldp q0, q1, [x8]` then `stp q0, q1, [sp]`
- Source setup: `mov x0, sp`
- Length setup: `mov w2, #0x20`
- CFG dominance: `True`
- Missing intervals: `[]`
- Scoped verdict: `CLEAN_NEGATIVE_STATIC_CONSTANT_SOURCE`
- Broader review: `OPEN`

## Conclusion

Both builds copy a fixed 32-byte record from the kernel `__const` region into the stack and pass that stack range to the exact copyout call. This closes only the fixed-source initialization question; destination provenance, reachability, and broader kernel R/W questions remain open.

