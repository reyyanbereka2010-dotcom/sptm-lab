# Copyout finite-csel length recheck

Host-only, hash-pinned recheck for the paired finite-length `csel` callsites.

## Boundary

This receipt proves only scoped stack-source initialization. It does not prove or test a kernel leak, kernel read, kernel write, or an exploit primitive.

- Schema: `copyout-csel-length-recheck-v1`
- 24A446 kernel SHA-256: `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71`
- 24B156 kernel SHA-256: `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4`
- Receipt input context hash: `aaae94b0df98b3a6fb0ba976b17d1ba675afb288c7d92285b831b2de4d1fd9d5`

## 24A446

- Callsite: `0xfffffff00a420980`
- Length selector: `csel x2, x21, x8, eq` at `0xfffffff00a420974`
- Possible lengths: `[303, 336]`
- Source setup: `mov x0, sp` at `0xfffffff00a420978`
- Direct initializer coverage: `[0, 336]`
- Missing bytes by length: `{'0x12f': [], '0x150': []}`
- Scoped verdict: `CLEAN_NEGATIVE_STACK_INITIALIZATION`
- Broader review: `OPEN`

## 24B156

- Callsite: `0xfffffff00a4617bc`
- Length selector: `csel x2, x21, x8, eq` at `0xfffffff00a4617b0`
- Possible lengths: `[303, 336]`
- Source setup: `mov x0, sp` at `0xfffffff00a4617b4`
- Direct initializer coverage: `[0, 336]`
- Missing bytes by length: `{'0x12f': [], '0x150': []}`
- Scoped verdict: `CLEAN_NEGATIVE_STACK_INITIALIZATION`
- Broader review: `OPEN`

## Conclusion

Both possible copy lengths are fully covered by unconditional early stack stores. This closes only the finite stack-initialization question at these two callsites; it adds no kernel R/W conclusion.

