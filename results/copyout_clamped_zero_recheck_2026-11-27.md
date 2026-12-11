# Copyout clamped-zero recheck

Host-only, hash-pinned recheck for the paired clamped-length copyout rows.

## Boundary

This receipt proves only the bounded source range and its stack initialization. It does not prove or test a kernel leak, kernel read, kernel write, caller reachability, or an exploit primitive.

- Schema: `copyout-clamped-zero-recheck-v1`
- 24A446 kernel SHA-256: `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71`
- 24B156 kernel SHA-256: `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4`

## 24A446

- Copyout callsite: `0xfffffff00a5bdd40`
- Length model: `x19 = min(unsigned w8, 0x1a8)`
- Possible length range: `[0, 424]`
- Source setup: `mov x0, sp`
- Zeroing coverage: `[0, 424]`
- CFG dominance: `True`
- Active stack changes after zeroing: `[]`
- Missing intervals: `[]`
- Scoped verdict: `CLEAN_NEGATIVE_STACK_INITIALIZATION`
- Broader review: `OPEN`

## 24B156

- Copyout callsite: `0xfffffff00a600930`
- Length model: `x19 = min(unsigned w8, 0x1a8)`
- Possible length range: `[0, 424]`
- Source setup: `mov x0, sp`
- Zeroing coverage: `[0, 424]`
- CFG dominance: `True`
- Active stack changes after zeroing: `[]`
- Missing intervals: `[]`
- Scoped verdict: `CLEAN_NEGATIVE_STACK_INITIALIZATION`
- Broader review: `OPEN`

## Conclusion

Both builds clamp the copy length to at most 0x1a8 and copy from a stack range fully initialized by the dominating zero-fill. This closes only the exact stack-source initialization question; destination provenance, reachability, and broader kernel R/W questions remain open.

