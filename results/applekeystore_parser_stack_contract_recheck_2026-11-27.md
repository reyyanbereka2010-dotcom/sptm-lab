<!--
[INPUT]: hash-pinned 24A446 and 24B156 kernelcaches, the independent
        AppleSEPKeyStore parser recheck, and the six stack/computed caller
        paths identified in the stripped core kernel.
[OUTPUT]: a bounded stack-record, lifetime, control-flow, and source-contract
          classification for the downstream parser residual.
[POS]: host-only follow-up to the AppleSEPKeyStore parser-bound lead. It
       closes only stack-record safety and preserves the missing source-capacity
       proof as OPEN.
-->

# AppleSEPKeyStore parser stack-contract recheck — 2026-11-27

Date: 2026-11-27  
Scope: host-only static analysis of iOS 27.0.1 `24A446` and iOS 27.2.1
`24B156`. No MiPhone I/O, installation, recovery, firmware operation, or
trigger construction was performed.

## Build-specific evidence

| Question | 24A446 | 24B156 | Result |
|---|---|---|---|
| Downstream parser | `0xfffffff00a7a5fcc` | `0xfffffff00a7e9a98` | Same normalized parser structure |
| Table-entry formation | `add x8, x12, x10, lsl #3` at `0xfffffff00a7a602c`; load at `0xfffffff00a7a6040` | `add x8, x12, x10, lsl #3` at `0xfffffff00a7e9af8`; load at `0xfffffff00a7e9b0c` | No independent pre-load table-span check |
| Six stack/computed callers | Parent `0xfffffff00a7a8bc4`; calls at `0xfffffff00a7a8f34` through `0xfffffff00a7a907c` | Parent `0xfffffff00a7ec698`; calls at `0xfffffff00a7eca08` through `0xfffffff00a7ecb50` | Relocation-equivalent caller family |
| Stack-record writes | `[x0+0x50]`, `[x0+0x40]`, `[x0+0xb0]` at `0xfffffff00a7a9fd4`–`0xfffffff00a7a9fdc` | Same fields at `0xfffffff00a7edaa8`–`0xfffffff00a7edab0` | All remain inside the local frame |

The six stack/computed callers load the parser arguments from initialized local
record fields:

```text
24A446:
0xfffffff00a7a8f20  ldr x0, [sp, #0x90]
0xfffffff00a7a8f24  ldr x1, [sp, #0x80]

24B156:
0xfffffff00a7ec9f4  ldr x0, [sp, #0x90]
0xfffffff00a7ec9f8  ldr x1, [sp, #0x80]
```

The parent frame subtracts `0x320` bytes and passes `x0 = sp + 0x40`. The
record writes therefore land at `sp+0x80`, `sp+0x90`, and `sp+0xf0`. The local
record is initialized and remains live through these parser calls.

## Validator dominance

Both builds contain a related outer `C00C` validator:

| Build | Validator | Count check | Validator call |
|---|---:|---|---:|
| 24A446 | `0xfffffff00a7a861c` | `(length - 0xc) >> 3` check at `0xfffffff00a7a86a8` | `0xfffffff00a7a9e98` |
| 24B156 | `0xfffffff00a7ec0f0` | `(length - 0xc) >> 3` check at `0xfffffff00a7ec17c` | `0xfffffff00a7ed96c` |

The check does not dominate every downstream parser call. In 24A446, a parser
call at `0xfffffff00a7a990c` occurs before the validator call. The
relocation-equivalent 24B156 parser call is `0xfffffff00a7ed3e0`, before the
validator call at `0xfffffff00a7ed96c`. The six-call parent also reaches its
parser calls through an internal helper without a direct validator call.

## Conservative classification

| Boundary | Verdict |
|---|---|
| Stack-record write bounds | **CLEAN NEGATIVE.** The writes stay inside the initialized local frame. |
| Local record lifetime | **CLEAN NEGATIVE.** The record remains live through the reviewed parser calls. |
| Universal C00C count-check dominance | **REFUTED.** The validator is not on every parser path. |
| Pre-load parser table-span check | **OPEN.** The indexed entry load precedes an independently proven span check in both images. |
| Underlying source capacity | **OPEN.** The source pointer and forwarded length are produced by earlier internal helpers, and capacity is not proven at every callsite. |
| Underlying source lifetime | **OPEN.** The full ownership interval through the parser call is not proven. |
| Arbitrary kernel read/write | **NOT DEMONSTRATED.** No caller-selected address/value pair or stable disclosure was observed. |

The narrowest remaining question is whether the pointer and length placed in
the record's `+0x50` and `+0x40` fields remain backed by a live allocation whose
capacity covers the forwarded length at the six stack/computed callsites and
at `0xfffffff00a7a990c` / `0xfffffff00a7ed3e0`. Until that contract is proven,
the parser remains an **OPEN possible OOB-read/disclosure lead**, not a
confirmed `kread` primitive.
