<!--
[INPUT]: depends on the pinned 24A446 decompressed kernelcache, the G5
        `copyout` census, and the ARM64e traces for the allocator-backed
        cursor-output family at `a834970`, `a834ea0`, `a835388`, and
        `a5c6b54`.
[OUTPUT]: records four exact source-and-span proofs for allocator-backed
          copyout rows and updates the resolved-size classification.
[POS]: host-only source-and-size receipt for the G5 copyout continuation.
      It does not convert bounded internal output into arbitrary kread or
      kwrite, and it does not claim device reachability.
-->

# G5 copyout cursor-span recheck — 24A446 — 2026-11-23

## 1. Core implementation

This is a host-only ARM64e recheck of three exact `copyout` rows in the pinned
24A446 kernelcache. The earlier allocator pass identified the source
allocations but could not normalize the cursor-span arithmetic. No device
action was performed.

### `a834970`: 0x100-byte record blocks

The function allocates `x20` bytes at `a8347f8`, keeps the allocation base in
`x21`, and the end in `x25 = x21 + x20`. Each internal record appends a fixed
`0x100` bytes and advances the cursor `x21`. Before the exact row at
`0xfffffff00a834970`, it computes:

```text
remaining = x25 - x21
copy_len  = record_count << 8
copy_len <= remaining
```

The `b.hi` failure branch rejects the copy when the relation is false. The
source register is the allocator-backed cursor `x21`.

### `a834ea0`: variable cursor span

The function allocates `x20` bytes at `a834d8c`, keeps the base in `x21`, and
the end in `x25`. The list walker advances the cursor and computes the pending
span as `x2 = x8 - x21`. The exact row at `0xfffffff00a834ea0` is reached only
after these checks:

```text
remaining = x25 - x21
reject if remaining underflows
reject if x2 > remaining
copyout(x21, user_destination, x2)
```

The source is the allocator-backed cursor. The length is therefore within the
remaining allocation span.

### `a835388`: paired variable cursor span

The sibling function allocates `x20` bytes at `a835178`, keeps the base in
`x21`, and the end in `x25`. At `0xfffffff00a835388`, the path computes the
same cursor span and checks it against `x25 - x21` before calling `copyout`.
The non-wrapping path also checks the user-side cursor and the allocation end;
the wrap/failure branches go to the `brk` guard or the non-copy path.

The three exact rows are clean static negatives for an undersized source and
arbitrary source selection. They move the 37 allocator-resolved G5 copyout
sites from 10 converged and 27 unknown size relations to 13 converged and 24
unknown.

### `a5c6b54`: 0x80-byte cursor span

The function allocates `record_count << 7` bytes at `a5c69f4` into `x27` and
stores the end pointer `x27 + allocation_size` at `[sp, #8]`. The output loop
uses the same `x27` register as its cursor, checks each `0x80`-byte write
against the end pointer and the allocation base, and advances the cursor only
after the checks pass. At the exact row, it computes `remaining = end - x27`,
rejects underflow, and rejects `record_count << 7` when it exceeds `remaining`.
The source is the checked cursor and the copy length is the checked
record-count product.

All four exact rows are clean static negatives for an undersized source and
arbitrary source selection. They are bounded internal output, not arbitrary
`kread`, and no arbitrary `kwrite` primitive was demonstrated. The 37
allocator-resolved G5 copyout rows now classify as 29 converged and 8 unknown,
with zero concrete suspects. The other 513 copyout sites remain outside
allocator provenance recovery.

## 2. Taste self-check

- Each row has an explicit allocator base, allocation end, source cursor, and
  remaining-span check.
- The fixed-record and variable-span cases are kept separate.
- The `brk` guards are not treated as device evidence.
- Bounded internal output is not reported as arbitrary `kread`.
- No `kwrite` path was demonstrated.
- MiPhone was not contacted, installed to, flashed, restored, updated,
  rebooted, or moved into recovery.

## 3. Suggestions for improvement

1. Recheck the remaining 8 allocator-resolved unknown relations for the same
   base/end and cursor-span patterns.
2. Prioritize any row where the source cursor is loaded from an object field
   after the allocation span check rather than derived locally.
3. Keep the 513 non-resolved source rows open until their provenance is
   recovered independently.

