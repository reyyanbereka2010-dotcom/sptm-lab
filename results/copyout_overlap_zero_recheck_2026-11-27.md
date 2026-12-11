# Copyout overlapping-zero recheck

Host-only, hash-pinned recheck for the paired 0x4c-clamped copyout rows.

## Boundary

This receipt proves only the bounded source range and its stack initialization. It does not prove or test a kernel leak, kernel read, kernel write, caller reachability, or an exploit primitive.

- Schema: `copyout-overlap-zero-recheck-v1`
- 24A446 kernel SHA-256: `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71`
- 24B156 kernel SHA-256: `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4`

## 24A446

- Copyout callsite: `0xfffffff00a774220`
- Length model: `x2 = min(unsigned input x2, 0x4c)`
- Possible length range: `[0, 76]`
- Source setup: `mov x0, sp`
- Overlapping-store coverage: `[0, 76]`
- CFG dominance: `True`
- Active stack changes after zeroing: `[]`
- Missing intervals: `[]`
- Scoped verdict: `CLEAN_NEGATIVE_STACK_INITIALIZATION`
- Broader review: `OPEN`

## 24B156

- Copyout callsite: `0xfffffff00a7b793c`
- Length model: `x2 = min(unsigned input x2, 0x4c)`
- Possible length range: `[0, 76]`
- Source setup: `mov x0, sp`
- Overlapping-store coverage: `[0, 76]`
- CFG dominance: `True`
- Active stack changes after zeroing: `[]`
- Missing intervals: `[]`
- Scoped verdict: `CLEAN_NEGATIVE_STACK_INITIALIZATION`
- Broader review: `OPEN`

## Conclusion

Both builds clamp the copy length to at most 0x4c and initialize the complete selected stack range through overlapping stores. This closes only the exact stack-source initialization question; destination provenance, reachability, and broader kernel R/W questions remain open.

