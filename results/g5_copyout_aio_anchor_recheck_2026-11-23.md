<!--
[INPUT]: depends on the pinned 24A446 decompressed kernelcache, the G5
        `copyout` census, and the ARM64e traces for `_aio_anchor` and its
        fixed-record walker.
[OUTPUT]: records one allocator-backed copyout row whose source and length
          relation are now proven, and updates the allocator-resolved
          size-relation classification.
[POS]: host-only source-and-size receipt for the G5 copyout continuation.
      It does not convert bounded internal output into arbitrary kread or
      kwrite, and it does not claim device reachability.
-->

# G5 copyout `_aio_anchor` recheck — 24A446 — 2026-11-23

## 1. Core implementation

This is a host-only ARM64e recheck of the exact `copyout` row at
`0xfffffff00a7eb664` in the pinned 24A446 kernelcache. The row was one of the
37 sites whose source traced to a structural allocator, but the earlier pass
could not prove the relationship between the allocation size and the copy
length. No device action was performed.

The row is reached from the `_aio_anchor`-area function beginning at
`0xfffffff00a7eac50`. The relevant path is:

```text
0xfffffff00a7eb5e4  load global record-size cap
0xfffffff00a7eb5f4  x19 = min(x23, global_cap * 56)
0xfffffff00a7eb610  kalloc_type_impl(..., x19, 4) -> x20
0xfffffff00a7eb628  x2 = x19, x3 = x20
0xfffffff00a7eb62c  call fixed-record walker a2ff548
0xfffffff00a7eb638  count = [sp + 0x10]
0xfffffff00a7eb63c  x2 = count * 56
0xfffffff00a7eb658  skip copyout when x2 == 0
0xfffffff00a7eb660  x0 = x20, x1 = x22
0xfffffff00a7eb664  copyout(x20, x22, count * 56)
```

The source register at the exact row is `x20`, the return value of the
internal allocator. The destination register is `x22`, which is the caller's
output pointer. The source is therefore kernel-owned allocation storage and
is not selected from the requested user destination or from a caller-supplied
kernel address.

The helper at `0xfffffff00a2ff548` makes the size relation explicit. Its
record loop performs `subs x11, x2, #0x38` and exits when the remaining
capacity is below `0x38`. Each accepted record copies exactly `0x38` bytes to
`x3`, increments the output count in `x21`, and carries the reduced capacity
forward in `x2`. It stores `x21` at the caller's `[sp + 0x10]` and returns.

At the caller, `x2` is then computed as:

```text
copy_len = count * 0x38
```

Because the walker emits a record only after the remaining capacity passes
the `0x38` test, `count * 0x38` is no larger than the allocation capacity
`x19`. The later `min(count, 0x7fffffff)` only writes the externally returned
record count; it does not enlarge the already computed copy length. The zero
count branch skips `copyout`, and allocator failure returns before the row.

This closes the size relation for `0xfffffff00a7eb664`. It is a clean static
negative for an undersized allocator-backed source and for arbitrary source
selection. It is bounded internal record output, not arbitrary `kread`, and
there is no write-side primitive.

The allocator-resolved G5 copyout classification changes from 5 converged and
32 unknown size relations to 6 converged and 31 unknown. The total remains
37 of 550 allocator-resolved sites, with zero concrete suspects. The other
513 copyout sites remain outside allocator provenance recovery.

## 2. Taste self-check

- The proof uses the exact 24A446 instructions at the allocator, walker, and
  `copyout` call site.
- The source pointer and length relation are treated as separate claims.
- The external count clamp is not misreported as the copy-length guard.
- Bounded internal output is not reported as arbitrary `kread`.
- No `kwrite` path was demonstrated.
- MiPhone was not contacted, installed to, flashed, restored, updated,
  rebooted, or moved into recovery.

## 3. Suggestions for improvement

1. Recheck the remaining 31 allocator-resolved unknown relations before
   spending device time on any `copyout` row.
2. Prioritize rows where the source is allocator-owned and the copy length is
   derived from a user-influenced count without an adjacent capacity proof.
3. Keep the 513 non-resolved rows open until their source and allocator
   provenance are independently recovered.

