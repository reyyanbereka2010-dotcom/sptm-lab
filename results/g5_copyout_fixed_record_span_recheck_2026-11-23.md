<!--
[INPUT]: depends on the pinned 24A446 decompressed kernelcache, the G5
        `copyout` census, and ARM64e traces for allocator-backed fixed-record
        rows at `a46ada8`, `a47ac18`, `a46c304`, `a47b2c0`, `a48564c`,
        `a486588`, and `a7974a4`.
[OUTPUT]: records seven exact allocator-size and copy-length proofs and updates
          the resolved-size classification for the G5 copyout census.
[POS]: host-only source-and-size receipt for the G5 copyout continuation. It
      separates bounded internal output from arbitrary kread and kwrite and
      makes no device-reachability claim.
-->

# G5 copyout fixed-record span recheck — 24A446 — 2026-11-23

## 1. Core implementation

This is a host-only ARM64e recheck of seven exact `copyout` rows in the pinned
24A446 kernelcache. The earlier structural pass recovered the allocator call
for each row but could not normalize the size relation. No device action was
performed.

### `a46ada8` and `a47ac18`: flagged linked-list records

The sibling functions at `a46ada8` and `a47ac18` allocate `x24` bytes with
`kalloc_type_impl(…, x24, …)`, where `x24` is the counted flagged-node total
shifted left by five. The allocator result is `x23`. The code forms the end
pointer as `x4 = x23 + x24` and writes one `0x20`-byte record per accepted
node. Before each write it checks that the remaining span is at least
`0x20`, and it rejects cursors outside `[x23, x4]`.

At the exact rows, the returned record length is `written_count << 5`. The
path checks:

```text
remaining = x4 - x23
copy_len  = written_count << 5
copy_len <= remaining
copyout(x23, user_destination, copy_len)
```

The two rows therefore copy only the allocator-backed linked-list output.

The sibling at `a47b2c0` follows the same proof with a `0x20`-byte record
format. It allocates `x21` bytes at `a47b0bc`, forms the end pointer
`x13 = x27 + x21`, advances the output cursor by `0x20` per accepted node,
and records `written_count << 5`. The final path checks
`x13 - x27 >= copy_len` before copying from `x27`. It is the same bounded
linked-list output shape and is a clean negative for the exact row.

### `a46c304`: 0x24-byte linked-list records

The function counts the linked nodes and computes `x21 = node_count * 9 * 4`,
then allocates `x21` bytes into `x27`. It stores the end as
`x12 = x27 + x21`. Each accepted node consumes exactly `0x24` bytes and the
loop advances the destination by `0x24`. The final length is
`written_count * 0x24`.

Before the exact row, the code checks the final length against
`x12 - x27` and rejects underflow or an overlong request. The copyout source
is `x27`, the allocation result. The final length is therefore within the
allocation.

### `a48564c`: count-sized four-byte records

The function reads the kernel-owned record count from `[x19, #0x20]`,
allocates `count * 4` bytes at `a485470`, and keeps the returned base in
`x21`. It computes the returned allocation span as `x27 = (base + count * 4)
- base`. The later copyout length is derived from the same count field as
`count * 4`. The path checks that length against `x27` before the exact row.

The source is the allocator result and the copy length is the same checked
count-sized relation used for allocation. This closes the undersized-source
question for the exact row.

### `a486588`: clamped count-sized four-byte records

The function clamps the caller-visible count to an internally available
count in `w21`, allocates `ubfiz(w21, 2)` bytes at `a486540`, and passes that
same count to the producer. The producer result is clamped again with
`min(returned_count, w21)`. The exact row copies `ubfiz(selected_count, 2)`
bytes from the allocator result at `a486548`.

The allocation and copy length therefore use the same four-byte count after
both clamps. A zero count takes the non-copy path, and an allocation failure
does not reach the exact row.

### `a7974a4`: clamped four-byte result records

The function clamps the requested byte count to `0x800` in `x24`, allocates
`x24 & ~0x3` bytes, and sets `x23 = x24 >> 2` as the maximum four-byte record
count. The internal helper returns a record count in `w0`; the caller selects
the smaller of that return value and `x23`, then copies `selected_count << 2`
bytes.

Thus the exact row satisfies:

```text
allocation_size = x24 & ~0x3
selected_count <= x24 >> 2
copy_len = selected_count << 2
copy_len <= allocation_size
```

The source is the fresh allocator result at `a79745c`. A zero-sized or failed
allocation takes the non-copy path.

All seven exact rows are clean static negatives for an undersized internal
source and caller-selected source selection. They are bounded internal record
outputs, not arbitrary `kread`; no arbitrary `kwrite` path was demonstrated.
The 37 allocator-resolved G5 copyout rows now classify as 20 converged and 17
unknown, with zero concrete suspects. The other 513 copyout sites remain
outside allocator-provenance recovery.

## 2. Taste self-check

- Each row has an explicit allocator result and a matching size relation.
- The linked-list rows retain their per-record span checks.
- The count-sized row uses the same count for allocation and copy length.
- The clamped row proves the floor-and-count relation before `copyout`.
- Bounded internal output is not reported as arbitrary `kread`.
- No `kwrite` path was demonstrated.
- MiPhone was not contacted, installed to, flashed, restored, updated,
  rebooted, or moved into recovery.

## 3. Suggestions for improvement

1. Recheck the remaining 17 allocator-resolved unknown relations for the same
   base/end and fixed-record patterns.
2. Prioritize rows whose allocator size is produced by a helper return or an
   object field, because the current structural pass does not normalize those
   relations automatically.
3. Keep the 513 non-resolved source rows open until their allocator identity
   and size flow are recovered independently.

