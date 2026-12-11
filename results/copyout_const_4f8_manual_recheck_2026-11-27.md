<!--
[INPUT]: the hash-pinned 24A446 and 24B156 kernelcaches, the artifact-keyed
        copyout residual rows, and the direct ARM64e traces for the paired
        constant-length 0x4f8 rows.
[OUTPUT]: records a scoped clean negative for the reviewed stack-source
          initialization and stack-coordinate contract without changing the
          generated residual counters or claiming a kernel read/write
          primitive.
[POS]: host-only manual recheck for one A446/B156 copyout residual pair. It
       narrows the unresolved census while preserving all unrelated rows as
       OPEN.
-->

# Copyout constant-`0x4f8` pair — manual recheck (2026-11-27)

Date: 2026-11-27  
Target: iOS 27.0.1 build `24A446`  
Comparison: iOS 27.2.1 build `24B156`  
Mode: host-only static analysis; no device operation

## 1. Scope

The artifact-keyed residual gate reports one `sp-moved` row per build with a
constant `0x4f8` copy length and source offset `0x20`:

| Build | Function start | Copyout site | Source | Length | Reported stack movement |
|---|---|---|---|---:|---|
| 24A446 | `0xfffffff00a7eec00` | `0xfffffff00a7eed1c` | `[sp+0x20]` | `0x4f8` | `0xfffffff00a7eecac` |
| 24B156 | `0xfffffff00a8327d8` | `0xfffffff00a8328f4` | `[sp+0x20]` | `0x4f8` | `0xfffffff00a832884` |

This review covers only that pair. It does not rewrite the generated residual
JSON and does not close other moved-stack or undecidable-length rows.

## 2. Evidence

Both functions use the same frame contract after build relocation:

1. The function subtracts `0x520` from `sp`.
2. The copyout source is `sp + 0x20`.
3. A zero-fill helper receives that source and the exact size `0x4f8` before
   the parser/provider calls.
4. The copyout call forwards the same source and the constant length `0x4f8`.
5. The only later stack adjustment is the epilogue `add sp, sp, #0x520`,
   which occurs after the copyout call.

The A446 helper and the B156 helper both clear the requested range. The
reported `sp_moved` address is the epilogue, not a stack-coordinate change
between source initialization and the copyout call.

## 3. Verdict

| Scope | Result |
|---|---|
| Source initialized before use | Clean negative; the complete `0x4f8` range is zero-filled |
| Source capacity versus selected length | Clean negative; selected length is exactly `0x4f8` |
| Stack-coordinate stability before copyout | Clean negative for this pair |
| Destination provenance | Outside this scoped recheck |
| Arbitrary kernel read/write | Not demonstrated |
| Other residual rows | Remain OPEN |

This pair is a **scoped clean static negative** for an uninitialized or
over-length stack-source copyout. The generated residual counters remain
unchanged because this receipt is a manual supplement to the path-sensitive
gate, not a replacement for it.

No install, launch, reboot, restore, update, or firmware operation was
performed.

