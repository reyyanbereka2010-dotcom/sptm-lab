<!--
[INPUT]: depends on the pinned 24A446 decompressed kernelcache, the G5
        `copyout` census, and the ARM64e traces for the two allocator-backed
        record-count paths in the kernel utility layer.
[OUTPUT]: records four exact allocator-backed copyout rows whose source and
          length relations are now proven, and updates the resolved-size
          classification.
[POS]: host-only source-and-size receipt for the G5 copyout continuation.
      It does not convert bounded internal output into arbitrary kread or
      kwrite, and it does not claim device reachability.
-->

# G5 copyout record-count recheck — 24A446 — 2026-11-23

## 1. Core implementation

This is a host-only ARM64e recheck of four exact `copyout` rows in the pinned
24A446 kernelcache. Both rows were traced to `kalloc_type_impl`, but the first
pass could not compare the allocator size with the later record-count length.
No device action was performed.

### `a7ec9dc`: sixteen-byte record allocation

The row at `0xfffffff00a7ec9dc` is in the record-list output path beginning at
`0xfffffff00a7ec714`.

```text
0xfffffff00a7ec958  x8 = internal record count from a231568
0xfffffff00a7ec984  x23 = x8 << 4
0xfffffff00a7ec99c  kalloc_type_impl(..., x23, 4) -> x24
0xfffffff00a7ec9b0  internal helper fills at most x25 records
0xfffffff00a7ec9b8  x0 = actual record count
0xfffffff00a7ec9c0  x9 = min(actual_count, requested_count)
0xfffffff00a7ec9c4  x9 = x9 << 4
0xfffffff00a7ec9cc  x21 = min(x9, caller capacity)
0xfffffff00a7ec9d0  x0 = x24, the allocation
0xfffffff00a7ec9dc  copyout(x24, user_destination, x21)
```

The allocation size is `requested_count * 16`. The final copy length is at
most `actual_count * 16`, and `actual_count` is clamped to
`requested_count`; it is also clamped to the caller's output capacity. The
source is the allocator result, not a caller-selected kernel address. The row
is therefore a clean static negative for an undersized source and arbitrary
source selection.

### `a7efa1c`: eight-byte record allocation

The row at `0xfffffff00a7efa1c` is in the record-output helper beginning at
`0xfffffff00a7ef988`.

```text
0xfffffff00a7ef9b0  clamp input count to the helper maximum
0xfffffff00a7ef9c4  x20 = clamped_count & 0x3fff8
0xfffffff00a7ef9e4  kalloc_type_impl(..., x20, 0) -> x21
0xfffffff00a7ef9f8  helper returns record_count in x22
0xfffffff00a7efa08  x8 = record_count << 3
0xfffffff00a7efa10  x2 = min(x8, x20)
0xfffffff00a7efa14  x0 = x21, the allocation
0xfffffff00a7efa1c  copyout(x21, user_destination, x2)
```

The explicit `csel` at `0xfffffff00a7efa10` makes the relation independent of
the helper's record-count semantics: the copy length cannot exceed `x20`, the
allocation-size argument. The null-allocation and negative-count paths skip
the copy or return an error. This row is a clean static negative for an
undersized source and arbitrary source selection.

### `a7ee9fc`: eight-byte table-entry allocation

The row at `0xfffffff00a7ee9fc` is in the table-entry output helper beginning
at `0xfffffff00a7ee95c`.

```text
0xfffffff00a7ee99c  kalloc_type_impl(..., x21, 4) -> x23
0xfffffff00a7ee9e8  helper a2c0454(x23, x25, ...) returns entry_bytes
0xfffffff00a7ee9f0  x2 = sign_extend(entry_bytes)
0xfffffff00a7ee9f4  x0 = x23, the allocation
0xfffffff00a7ee9fc  copyout(x23, user_destination, x2)
```

The allocator size is `x21 = x25 * 8`. The helper at
`0xfffffff00a2c0454` writes one eight-byte table entry per accepted item,
increments its count, and returns `count * 8`; its loop is bounded by the
caller-supplied `x25` entry count. Therefore the returned byte count is no
larger than the allocation-size argument. The exact source is the allocator
result, and the row is a clean static negative for an undersized source and
arbitrary source selection.

### `a7ee19c`: bounded list-entry output

The row at `0xfffffff00a7ee19c` is in the list-entry output function beginning
at `0xfffffff00a7ee018`.

```text
0xfffffff00a7ee04c  requested entry count = x2 >> 3
0xfffffff00a7ee054  x25 = min(internal_count, requested_count)
0xfffffff00a7ee058  x21 = x25 << 3
0xfffffff00a7ee070  kalloc_type_impl(..., x21, 4) -> x23
0xfffffff00a7ee104  loop count x26 advances while x26 < x25
0xfffffff00a7ee160  x25 = x26 << 3
0xfffffff00a7ee190  x2 = x25 & 0x7fffffff8
0xfffffff00a7ee194  x0 = x23, the allocation
0xfffffff00a7ee19c  copyout(x23, user_destination, x2)
```

The loop cannot emit more than the `x25` entries used to size the allocation.
The final length is therefore at most `x25 * 8`, and the mask removes the
sign/high-bit range rather than increasing it. The source is the allocator
result. This is a clean static negative for an undersized source and arbitrary
source selection.

The four rows move the 37 allocator-resolved G5 copyout sites from 6
converged and 31 unknown size relations to 10 converged and 27 unknown.
There are still zero concrete suspects. The other 513 copyout sites remain
outside allocator provenance recovery. None of the four rows demonstrates
arbitrary `kread` or any `kwrite` primitive.

## 2. Taste self-check

- Each size proof follows the exact allocation and final `copyout` registers.
- The count-to-byte multipliers are included in the comparison.
- Caller-capacity clamps are not treated as address-selection primitives.
- Bounded internal record output is not reported as arbitrary `kread`.
- No `kwrite` path was demonstrated.
- MiPhone was not contacted, installed to, flashed, restored, updated,
  rebooted, or moved into recovery.

## 3. Suggestions for improvement

1. Recheck the remaining 29 allocator-resolved unknown relations with the
   same explicit count-to-byte method.
2. Prioritize rows where a user-influenced count reaches `copyout` without a
   visible min, span, or fixed-size check.
3. Keep all non-resolved source rows open until their source provenance is
   recovered independently.

