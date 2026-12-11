<!--
[INPUT]: depends on the pinned 24A446 decompressed kernelcache, the G5
        `copyout` census, and ARM64e traces for the capacity-clamped rows at
        `a3682b0`, `a52a410`, `a56ce28`, `a56eed4`, `a56fa34`, `a5a3ff8`,
        `a426ac0`, `a7262cc`, `a420e3c`, `a6fd334`, `a56995c`, `a7601010`,
        `a775c10`, and `a772994`.
[OUTPUT]: records fourteen exact allocator-capacity and copy-length proofs and
          updates the resolved-size classification for the G5 copyout census.
[POS]: host-only source-and-size receipt for the G5 copyout continuation. It
      separates bounded internal output from arbitrary kread and kwrite and
      makes no device-reachability claim.
-->

# G5 copyout fixed-capacity recheck — 24A446 — 2026-11-23

## 1. Core implementation

This is a host-only ARM64e recheck of fourteen exact `copyout` rows in the
pinned 24A446 kernelcache. Each row has either a direct capacity clamp or a
fixed allocator request that is larger than the exact copy. The separate
device receipt is not used as evidence for these host-only bounds.

### `a3682b0`: second-allocation clamp

The function derives `x26` from the bounded input span, allocates a first
buffer of `x26 << 5` bytes into `x22`, then allocates a second buffer of
`x26 << 2` bytes into `x25`. At the exact row it computes
`x23 = x26 << 2`, selects `min(x27, x23)` into `x26`, and calls:

```text
source       = x25
allocation   = x26_original << 2
copy_len     = min(x27, x26_original << 2)
```

The second allocation is the source, and the final length cannot exceed its
allocation size. The first allocation is not used as the `copyout` source at
this row.

### `a52a410`: fixed 0x10-byte object field

The enclosing function obtains `x19` from `kalloc_type_impl` with a fixed
`0x8004`-byte request at `a52a188`. The exact row uses source `x19 + 0x54`,
the user destination from the object field at `x28 + 0x10`, and a fixed
`0x10`-byte length. The source interval ends at `x19 + 0x64`, well within
the fixed allocation.

### `a56ce28`: 0x54-byte cursor records

The function computes an allocation size as an internal count times `0x54`
and stores the result in `x19`. The allocation result is `x20`, and the end
pointer is `x20 + x19`. Each record write checks that `cursor + 0x54` is at or
below that end before storing the record. The exact path computes the total
bytes written as the original byte count minus the remaining count and uses
that total as `x2` for `copyout(x20, user_destination, x2)`.

The output length is therefore the sum of records that passed the same
allocation-end check. The source is the allocation base and cannot be
overrun by the final copy.

### `a56eed4`: fixed 0x129-byte record

The function allocates a fixed `0x8004`-byte buffer at `a56e640` or
`a56ee3c`, depending on the branch. The list loop admits a record only when
`(record_index + 1) * 0x129` is no larger than the available byte count. The
exact row copies one `0x129`-byte record from the allocator result at `x20`.

The copied record is substantially smaller than the fixed allocation, and
the loop's count check prevents a record from being accepted without the
corresponding available span.

### `a56fa34`: fixed 0x98-byte record

The function allocates an `0x8000`-byte buffer at `a56f8b8` into `x19`. Its
record loop advances the user/output cursor by `0x98` only after the
internal index check. The exact row copies a fixed `0x98` bytes from the
allocator result `x19`. The source capacity is therefore larger than the
exact copy, and the row does not select a caller-provided kernel source.

### `a5a3ff8`: fixed 0x280-byte object snapshot

The function allocates an `0x8004`-byte buffer at `a5a3f08` into `x19`, fills
the object snapshot within the first `0x280` bytes, and checks the object
range before the snapshot write. The exact row copies a fixed `0x280` bytes
from `x19` to the user destination. The copy remains within the fixed
allocation even when the producer callback succeeds.

### `a426ac0`: exact zero-capacity branch

The function derives the record count in `x27`, computes the allocation size
as `x27 << 2` in `x22`, and stores that same size at `[sp]` immediately after
the allocator returns `x21`. The exact row is reached only through the
`x27 == 0` branch. It passes `x21` as the source and reloads `[sp]` as the
copy length, so the exact row has allocator-size equality and a zero-byte
copy on the observed branch.

### `a7262cc`: returned-count clamp against the allocation count

The function clamps the allocation count to at most `0x20000` in `x9`, then
allocates `x9 * 0x68` bytes into `x22`. The helper accumulates a returned
record count in `x27`. Before the exact row, the code selects
`min(x27, x9)`, multiplies that count by `0x68`, and copies from `x22`.
Therefore the copy length cannot exceed the allocation size, independent of
the helper's returned count.

### `a420e3c`: typed object capacity covers the source interval

The enclosing function passes the typed descriptor at
`0xfffffff007c722f0` to the `a24541c` typed allocator sibling with a zero
size override. The descriptor's fixed object-size field at `+0x2c` is
`0xa10`. The exact source is `x19 + 0x198`, and the copy length is the fixed
`0x878` bytes:

```text
source_start = x19 + 0x198
source_end   = x19 + 0x198 + 0x878 = x19 + 0xa10
typed_size   = 0xa10
```

The source interval therefore ends exactly at the typed allocation boundary.
The row is a clean static negative for an undersized typed source. The typed
source is allocator-owned and the user controls only the destination; no
arbitrary `kread` or `kwrite` follows from this row.

### `a6fd334`: authenticated callback count is capacity-bounded

The enclosing function computes `x22` as the internal record capacity,
allocates `x22 << 5` bytes through `a244988`, and initializes the callback
output structure at `sp + 8` as:

```text
[sp + 0x08] = output buffer
[sp + 0x10] = count = 0
[sp + 0x18] = capacity = x22
```

It invokes the authenticated in-image callback at `a6fff9c` through
`a74c650`. That callback checks `count < capacity` before each next record,
writes one `0x20`-byte record at `buffer + (count << 5)`, and increments the
count only after the record write. The final row loads the count from
`[sp + 0x10]`, multiplies it by `0x20`, and copies from the same allocation.

Consequently `count <= x22` and `count * 0x20 <= x22 * 0x20`, which is the
allocation size. The callback contract closes the apparent missing caller
clamp. This row is a clean static negative for an undersized callback output;
it is not an arbitrary `kread` or `kwrite` path.

### `a56995c`: fixed typed allocation matching the copy

The exact branch obtains `x24` from `a24541c` using the type descriptor at
`0xfffffff007c773b0`. The descriptor's size field records `0x408`, matching
the fixed `0x408`-byte `copyin` into `x24` and the fixed `0x408`-byte
`copyout` at the exact row. The source is the typed allocator result, not a
caller-selected kernel pointer, and its fixed capacity matches the copied
record.

### `a7601010`: 0x805-byte allocation with strict length cap

The function allocates a fixed `0x805`-byte buffer into `x21` at `a760fb0`.
The candidate length is `x24`, derived from the internal helper result plus
five bytes, and the caller-side capacity is `x22`. The exact path selects
`min(x22, x24)` into `x2`, stores it as the response length, rejects every
length `>= 0x806`, and then calls `copyout(x21, user_destination, x2)`.
Thus the copied length is at most `0x805`, equal to or below the allocation.

### `a775c10`: exact 0x648-byte allocation and copy

The exact branch allocates `0x648` bytes into `x19` at `a775a30`. The source
at `a775c10` is that allocator result, and the copy length is the fixed
`0x648` constant. The later cleanup also frees `x19` with the same `0x648`
size, confirming that the exact row uses the allocation as its source.

### `a772994`: fixed 0x18-byte record stride

The only tail caller of the enclosing function passes a fixed `0x18` record
size. The function multiplies that size by the internal entry count, allocates
the product into `x20`, starts the output cursor at zero, and advances the
cursor by the same fixed `0x18` stride for each record. The loop checks
`cursor < allocation_size` before writing the next record. The exact row uses
the cursor `x21` as the copy length, so the copied span cannot exceed the
allocation. The fixed caller argument also rules out a caller-selected stride
overflow at this row.

All fourteen exact rows are clean static negatives for an undersized internal
source and caller-selected source selection. They are bounded internal output,
not arbitrary `kread`; no arbitrary `kwrite` path was demonstrated. The 37
allocator-resolved G5 copyout rows now classify as 36 converged and 1
unknown, with zero concrete suspects. The remaining unknown allocator-resolved
row is `aa3a238`; the other 513 copyout sites remain
outside allocator-provenance recovery.

## 2. Taste self-check

- The `a3682b0` proof follows the actual second allocation used as the source.
- The `a426ac0` proof is scoped to its zero-count branch; it does not imply a
  nonzero output path.
- The `a7262cc` proof uses the pre-allocation count, not only the helper's
  returned count.
- The `a420e3c` proof uses the typed descriptor's `+0x2c = 0xa10` field and
  the exact `0x198 + 0x878 = 0xa10` source interval.
- The `a6fd334` proof follows the authenticated callback's output structure
  and its count-before-next-record capacity check.
- The `a56995c` proof checks the typed descriptor's recorded `0x408` size
  against both the producer copy and the final copy.
- The `a7601010` proof keeps the strict `<0x806` check separate from the
  `min()` clamp.
- The `a775c10` proof follows the exact `0x648` allocator request and source
  through cleanup.
- The `a772994` proof uses the fixed `0x18` caller argument and the same
  stride in both allocation and cursor advancement.
- Fixed-size rows state the allocator request and exact copy size separately.
- Cursor records are closed only after the per-record end check is visible.
- Bounded internal output is not reported as arbitrary `kread`.
- No `kwrite` path was demonstrated.
- The separate MiPhone session is recorded in
  `results/krw_device_session_2026-11-23.md`; it is not used to prove these
  host-only size relations.

## 3. Suggestions for improvement

1. Recheck `aa3a238`: recover the indirect callback contract before treating
   the `strlen + 1` result as bounded by the `x23` allocation.
2. Keep the 513 non-resolved source rows open until their allocator identity
   and size flow are recovered independently.

