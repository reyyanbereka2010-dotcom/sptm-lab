<!--
[INPUT]: hash-pinned 24A446 and 24B156 kernelcaches and the generated
        copyout residual rows for the constant-0x410 source shape.
[OUTPUT]: records exact source capacity, initialization, copy length, and
          stack-coordinate evidence for one A446/B156 residual pair.
[POS]: host-only scoped clean-negative receipt. It does not close the
       aggregate residual ledger or claim a kernel read/write primitive.
-->

# Copyout constant-`0x410` recheck — 2026-11-27

Date: 2026-11-27  
Scope: host-only static analysis of iOS 27.0.1 `24A446` and iOS 27.2.1
`24B156`. No MiPhone I/O, installation, recovery, firmware operation, or
trigger construction was performed.

## Reviewed pair

| Build | Function start | Copyout site | Source | Length |
|---|---:|---:|---:|---:|
| 24A446 | `0xfffffff00a7efa78` | `0xfffffff00a7efb8c` | `sp + 0x18` | `0x410` |
| 24B156 | `0xfffffff00a833650` | `0xfffffff00a833764` | `sp + 0x18` | `0x410` |

These are the `sp-moved` residual rows whose reported stack movement points
to the function epilogue.

## Evidence

Both functions establish the same frame shape:

1. Save the callee-saved region.
2. Subtract `0x430` from `sp`.
3. Form the source at `sp + 0x18`.
4. Call the zero-fill helper with that source and length `0x410`.
5. Call `copyout` with the same source and the constant length `0x410`.
6. Restore the frame with `add sp, sp, #0x430` only after the copyout call.

The build-specific instruction ranges are:

| Build | Zero-fill setup | Copyout setup | Reported stack movement |
|---|---|---|---|
| 24A446 | `0xfffffff00a7efab4`–`0xfffffff00a7efac0` | `0xfffffff00a7efb7c`–`0xfffffff00a7efb8c` | `0xfffffff00a7efb2c` |
| 24B156 | `0xfffffff00a83368c`–`0xfffffff00a833698` | `0xfffffff00a833754`–`0xfffffff00a833764` | `0xfffffff00a833704` |

The initialized interval is `[sp+0x18, sp+0x428)`, which fits inside the
`0x430`-byte local frame. The epilogue adjustment occurs after the copyout
and cannot change the source coordinate used by it.

## Verdict

| Question | Result |
|---|---|
| Is the complete source range initialized? | **CLEAN_NEGATIVE** |
| Does the copy length exceed the initialized source? | **CLEAN_NEGATIVE** |
| Is the reported stack movement active before the copyout? | **No; epilogue only** |
| Does this receipt prove source, destination, or caller control? | **No; outside scope** |
| Does this receipt demonstrate arbitrary kernel read/write? | **No** |
| Status of other residual rows | **OPEN** |

This pair is a **scoped clean negative** for uninitialized-source,
source-over-read, and false stack-movement classification. The generated
residual JSON and aggregate counters remain unchanged because this receipt is
a manual supplement to the coverage gate.

## Verification boundary

- The pinned input validation passed for the 24A446 and 24B156 artifacts.
- The required iOS tooling check passed with `otool` available; optional
  `class-dump` remains absent.
- MiPhone was not modified or used for this recheck.

