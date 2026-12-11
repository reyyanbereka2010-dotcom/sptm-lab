# Copyout helper-fill recheck

Host-only, hash-pinned recheck for the five direct-coverage-incomplete rows in each build.

## Boundary

This receipt proves only scoped stack-source initialization. It does not prove or test a kernel leak, kernel read, kernel write, or an exploit primitive.

- Schema: `copyout-helper-fill-recheck-v1`
- Input receipt SHA-256: `2d2c344651da1498151e8747fb33ed6cfd1c9d699cb85ebd2d0a841e4a69de19`
- 24A446 kernel SHA-256: `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71`
- 24B156 kernel SHA-256: `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4`

## Helper body evidence

### 24A446

- `zero_fill` at `0xfffffff00aa84ee0`: verified exact body markers; `zero-fill`.
- `record_prefix` at `0xfffffff00a7ed8c8`: verified exact body markers; `record-prefix`.

### 24B156

- `zero_fill` at `0xfffffff00aac9cc0`: verified exact body markers; `zero-fill`.
- `record_prefix` at `0xfffffff00a8314a0`: verified exact body markers; `record-prefix`.

## 24A446 rows

Scoped clean negatives: **5**.

- `0xfffffff00a421540`: `CLEAN_NEGATIVE_STACK_INITIALIZATION`; remaining missing intervals `[]`; broader review `OPEN`.
- `0xfffffff00a7ed710`: `CLEAN_NEGATIVE_STACK_INITIALIZATION`; remaining missing intervals `[]`; broader review `OPEN`.
- `0xfffffff00a7ed7d8`: `CLEAN_NEGATIVE_STACK_INITIALIZATION`; remaining missing intervals `[]`; broader review `OPEN`.
- `0xfffffff00a7edcc4`: `CLEAN_NEGATIVE_STACK_INITIALIZATION`; remaining missing intervals `[]`; broader review `OPEN`.
- `0xfffffff00a7edf18`: `CLEAN_NEGATIVE_STACK_INITIALIZATION`; remaining missing intervals `[]`; broader review `OPEN`.

## 24B156 rows

Scoped clean negatives: **5**.

- `0xfffffff00a46237c`: `CLEAN_NEGATIVE_STACK_INITIALIZATION`; remaining missing intervals `[]`; broader review `OPEN`.
- `0xfffffff00a8312e8`: `CLEAN_NEGATIVE_STACK_INITIALIZATION`; remaining missing intervals `[]`; broader review `OPEN`.
- `0xfffffff00a8313b0`: `CLEAN_NEGATIVE_STACK_INITIALIZATION`; remaining missing intervals `[]`; broader review `OPEN`.
- `0xfffffff00a83189c`: `CLEAN_NEGATIVE_STACK_INITIALIZATION`; remaining missing intervals `[]`; broader review `OPEN`.
- `0xfffffff00a831af0`: `CLEAN_NEGATIVE_STACK_INITIALIZATION`; remaining missing intervals `[]`; broader review `OPEN`.

## Conclusion

The five previously unresolved rows per build are now scoped clean negatives for stack-source initialization after exact helper-call verification. The broader campaign remains open for other rows and does not gain an arbitrary kernel R/W conclusion from this receipt.

