# Copyout path-budget csel recheck

Host-only, hash-pinned loop-invariant recheck for the two path-budgeted final copyout rows.

## Boundary

This receipt proves only scoped stack-source initialization. It does not prove or test a kernel leak, kernel read, kernel write, or an exploit primitive.

- Schema: `copyout-budget-csel-recheck-v1`
- Input receipt SHA-256: `2d2c344651da1498151e8747fb33ed6cfd1c9d699cb85ebd2d0a841e4a69de19`
- 24A446 kernel SHA-256: `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71`
- 24B156 kernel SHA-256: `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4`

## 24A446

- Copyout callsite: `0xfffffff00a420ab8`
- Existing analyzer state: `path-state-budget`
- CFG blocks: `45`
- Zeroing block: `0xfffffff00a42079c`
- Call block: `0xfffffff00a420a4c`
- Dominance: `True`
- Possible lengths: `[255, 272]`
- Coverage: `[0, 272]`
- Missing intervals: `{'0xff': [], '0x110': []}`
- Scoped verdict: `CLEAN_NEGATIVE_STACK_INITIALIZATION`
- Broader review: `OPEN`

## 24B156

- Copyout callsite: `0xfffffff00a4618f4`
- Existing analyzer state: `path-state-budget`
- CFG blocks: `45`
- Zeroing block: `0xfffffff00a4615d8`
- Call block: `0xfffffff00a461888`
- Dominance: `True`
- Possible lengths: `[255, 272]`
- Coverage: `[0, 272]`
- Missing intervals: `{'0xff': [], '0x110': []}`
- Scoped verdict: `CLEAN_NEGATIVE_STACK_INITIALIZATION`
- Broader review: `OPEN`

## Conclusion

The finite length set and dominating zeroing block resolve the two path-budget rows for the narrow stack-initialization predicate. The original bounded analyzer receipt remains unchanged; destination provenance and broader security claims remain OPEN.

