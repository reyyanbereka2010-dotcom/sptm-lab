# Copyout bounded-length recheck

Host-only, hash-pinned recheck for the paired bounded-length copyout rows.

## Boundary

This receipt proves only scoped stack-source initialization. It does not prove or test a kernel leak, kernel read, kernel write, or an exploit primitive.

- Schema: `copyout-bounded-length-recheck-v1`
- 24A446 kernel SHA-256: `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71`
- 24B156 kernel SHA-256: `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4`

## 24A446

- Copyout callsite: `0xfffffff00a3dceac`
- Bound: `unsigned x19 <= 0x100 reaches the zeroing path`
- Length setup: `mov x2, x19` at `0xfffffff00a3dcea8`
- Source setup: `mov x0, sp` at `0xfffffff00a3dcea0`
- Zeroing block: `0xfffffff00a3dce04`
- CFG dominance: `True`
- Coverage: `[0, 256]`
- Missing intervals: `[]`
- Scoped verdict: `CLEAN_NEGATIVE_STACK_INITIALIZATION`
- Broader review: `OPEN`

## 24B156

- Copyout callsite: `0xfffffff00a41dcc0`
- Bound: `unsigned x19 <= 0x100 reaches the zeroing path`
- Length setup: `mov x2, x19` at `0xfffffff00a41dcbc`
- Source setup: `mov x0, sp` at `0xfffffff00a41dcb4`
- Zeroing block: `0xfffffff00a41dc18`
- CFG dominance: `True`
- Coverage: `[0, 256]`
- Missing intervals: `[]`
- Scoped verdict: `CLEAN_NEGATIVE_STACK_INITIALIZATION`
- Broader review: `OPEN`

## Conclusion

Both builds bound the copy length to the fully zero-initialized 0x100-byte local stack buffer before the exact copyout call. This closes only the narrow stack-initialization question; destination provenance and broader kernel R/W questions remain open.

