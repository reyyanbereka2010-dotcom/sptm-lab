<!--
[INPUT]: the hash-pinned 24A446 and 24B156 kernelcaches, the generated
        copyout residual row list, and the direct ARM64e traces for the
        paired dynamic-length rows whose length expression is `csel x2`.
[OUTPUT]: records a scoped clean negative for the reviewed stack-source and
          length contract without changing the generated residual counters or
          claiming a kernel read/write primitive.
[POS]: host-only manual recheck for one copyout residual pair. It narrows the
       unresolved census while preserving all unrelated rows as OPEN.
-->

# Copyout dynamic-length pair — manual recheck (2026-11-27)

Date: 2026-11-27  
Target: iOS 27.0.1 build `24A446`  
Comparison: iOS 27.2.1 build `24B156`  
Mode: host-only static analysis; no device operation

## 1. Scope

The generated residual list contains one `undecidable-length` row per build
whose length expression is `csel x2, x8, x9, lo` and whose source offset is
`208`. This receipt reviews only that pair. It does not rewrite the generated
row list and does not close the other moved-stack or undecidable-length rows.

## 2. Evidence

Both builds implement the same contract:

1. The candidate length is compared with `0x10`.
2. The alternate register contains the constant `0x10`.
3. The conditional select therefore produces `min(candidate, 0x10)` for the
   copy length.
4. The source is a 16-byte stack value initialized before the copyout call.
5. No stack-pointer adjustment occurs between the source initialization and
   the copyout call.

The A446 and B156 instruction sequences are structurally equivalent after
normalizing only relocated branch and call addresses. The source length and
source storage therefore have a matching 16-byte bound in both artifacts.

## 3. Verdict

| Scope | Result |
|---|---|
| Source initialized before use | Clean negative |
| Source capacity versus selected length | Clean negative; selected length is at most 16 bytes |
| Stack-coordinate stability | Clean negative for this pair |
| Destination provenance | Outside this scoped recheck |
| Arbitrary kernel read/write | Not demonstrated |
| Other residual rows | Remain OPEN |

This pair is a **scoped clean static negative** for an uninitialized or
over-length stack-source copyout. The result does not establish a caller-
selected kernel address, arbitrary kernel read, or arbitrary kernel write.

## 4. Accounting boundary

The machine-generated residual JSON remains unchanged. The artifact gate still
reports its original exhaustive OPEN counters because this manual receipt is
not a replacement for the path-sensitive analyzer. The pair is removed from
the unexplained set only for human review; the remaining rows require separate
receipts before they can be reclassified.

No install, launch, reboot, restore, update, or firmware operation was
performed.

