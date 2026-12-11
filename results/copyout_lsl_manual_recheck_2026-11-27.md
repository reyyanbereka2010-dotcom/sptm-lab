<!--
[INPUT]: the hash-pinned 24A446 and 24B156 kernelcaches, the generated
        copyout residual row list, and the independent ARM64e review of the
        dynamic `lsl x2, x8, #2` rows.
[OUTPUT]: records a scoped clean negative for the reviewed dynamic length and
          stack-source contract without changing generated residual counters.
[POS]: host-only manual recheck for one A446/B156 copyout pair. It narrows the
       unresolved census while preserving unrelated rows as OPEN.
-->

# Copyout dynamic-shift pair — manual recheck (2026-11-27)

Date: 2026-11-27  
Target: iOS 27.0.1 build `24A446`  
Comparison: iOS 27.2.1 build `24B156`  
Mode: host-only static analysis; no device operation

## 1. Scope

The generated residual list contains one `undecidable-length` row per build
whose length expression is `lsl x2, x8, #2` and whose source offset is `64`.
This receipt reviews only that pair. It does not rewrite the generated row
list and does not close the other moved-stack or undecidable-length rows.

## 2. Evidence

Both builds apply the same count contract before the copyout path:

1. The count is rejected when it is outside `1..17`.
2. The copy length is the count shifted left by two, so its maximum is
   `17 * 4 = 0x44` bytes.
3. The source is the stack interval `[sp+0x40, sp+0x84)`.
4. Stores before the copyout initialize that complete `0x44`-byte interval.
5. No stack-pointer adjustment occurs between initialization and the call.

The A446 and B156 instruction sequences are structurally equivalent after
normalizing relocated branch and call addresses. The source capacity covers
the maximum accepted dynamic length on both artifacts.

## 3. Verdict

| Scope | Result |
|---|---|
| Dynamic count bound | Clean negative; accepted count is 1–17 |
| Length calculation | Clean negative; maximum is 0x44 bytes |
| Source initialization | Clean negative; complete 0x44-byte range is initialized |
| Stack-coordinate stability | Clean negative for this pair |
| Arbitrary kernel read/write | Not demonstrated |
| Other residual rows | Remain OPEN |

This pair is a **scoped clean static negative** for an over-length or
uninitialized stack-source copyout. No source over-read, disclosure, kernel
read, or kernel write is established.

## 4. Accounting boundary

The machine-generated residual JSON remains unchanged. The artifact gate still
reports its original exhaustive OPEN counters because this manual receipt is
not a replacement for the path-sensitive analyzer. The pair is closed only for
this reviewed contract; the remaining rows require separate evidence.

No install, launch, reboot, restore, update, or firmware operation was
performed.

