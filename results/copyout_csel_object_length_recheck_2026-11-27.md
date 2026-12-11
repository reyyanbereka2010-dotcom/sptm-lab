<!--
[INPUT]: the hash-pinned 24A446 and 24B156 kernelcaches, the generated
        copyout residual row list, and the direct ARM64e traces for the pair
        whose object-derived length is clamped with `csel x2`.
[OUTPUT]: records a scoped clean negative for the reviewed object-length and
          stack-source contract without changing generated residual counters.
[POS]: host-only manual recheck for one A446/B156 copyout pair. It separates
       a bounded object field from the unresolved rows that lack a capacity
       proof.
-->

# Copyout object-length clamp — manual recheck (2026-11-27)

Date: 2026-11-27  
Target: iOS 27.0.1 build `24A446`  
Comparison: iOS 27.2.1 build `24B156`  
Mode: host-only static analysis; no device operation

## 1. Scope

The generated residual list contains one A446/B156 pair whose length
expression is `csel x2, x8, x9, lo` and whose source offset is `64`. This
receipt reviews only that pair. It does not rewrite the generated row list and
does not close unrelated moved-stack or undecidable-length rows.

## 2. Evidence

Both builds implement the same sequence:

1. Load an object field into `x8`.
2. Set `x9` to the constant `0x10`.
3. Select `min(x8, 0x10)` as the copy length.
4. Store the selected value back into the object bookkeeping field.
5. Reject the zero-value case before the copyout call.
6. Use the initialized 16-byte stack area as the source.

The source area is initialized before the call with a complete 16-byte zeroing
store. The A446 and B156 sequences are structurally equivalent after
normalizing relocated branch and call addresses, and neither sequence changes
the stack pointer between initialization and the call.

## 3. Verdict

| Scope | Result |
|---|---|
| Object-derived length | Clean negative; maximum is 16 bytes |
| Zero-length path | Rejected before the copyout call |
| Source initialization | Clean negative; source capacity is 16 bytes |
| Stack-coordinate stability | Clean negative for this pair |
| Arbitrary kernel read/write | Not demonstrated |
| Other residual rows | Remain OPEN |

This pair is a **scoped clean static negative** for an over-length or
uninitialized stack-source copyout. The object field is bounded at this call
site; this receipt does not claim that every object field in the broader census
has an independent capacity proof.

## 4. Accounting boundary

The machine-generated residual JSON remains unchanged. The artifact gate keeps
its original exhaustive OPEN counters because this manual receipt is not a
replacement for the path-sensitive analyzer. The pair is closed only for this
reviewed contract; remaining rows require separate evidence.

No install, launch, reboot, restore, update, or firmware operation was
performed.

