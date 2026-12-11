<!--
[INPUT]: depends on the pinned 24A446 decompressed kernelcache, the G5
        `copyout` census, and ARM64e traces for `a431d70` and helper
        `a423aa4`/`a3f13ec`.
[OUTPUT]: records one exact helper-return length proof for an allocator-backed
          `copyout` row and updates the resolved-size classification.
[POS]: host-only source-and-size receipt for the G5 copyout continuation. It
      keeps helper-bounded output separate from arbitrary kread and kwrite.
-->

# G5 copyout helper-length recheck — 24A446 — 2026-11-23

## 1. Core implementation

This is a host-only ARM64e recheck of `a431d70` in the pinned 24A446
kernelcache. No device action was performed.

### `a431d70`: helper-returned length stays within the allocation

The caller validates its requested capacity `x19` against the helper's
`0x2000` maximum, allocates exactly `x19` bytes into `x25`, and passes the same
`x19` as the output capacity to `a423aa4`. The helper passes that capacity to
`a3f13ec`, which builds the output backward from the end of the destination.

The relevant invariant is:

```text
destination_start = x25
destination_end   = x25 + x19
cursor            <= destination_end
returned_length   = destination_end - cursor
```

Before every string fragment is copied, `a3f13ec` computes the available
prefix span as `cursor - destination_start` and rejects a fragment when its
length plus its terminator exceeds that span. The cursor moves backward only
after the check. At the completion path, the helper computes
`destination_end - cursor`, stores that value through its output pointer, and
returns success. The caller loads that value and uses it as `x2` for
`copyout(x25, user_destination, x2)` at `a431d70`.

The returned length is therefore no larger than the `x19`-byte allocation.
The source is the allocator result, not an attacker-selected kernel address.

This exact row is a clean static negative for an undersized internal source
and caller-selected source selection. It is bounded internal output, not
arbitrary `kread`; no arbitrary `kwrite` path was demonstrated. The 37
allocator-resolved G5 copyout rows now classify as 33 converged and 4
unknown, with zero concrete suspects. The other 513 copyout sites remain
outside allocator-provenance recovery.

## 2. Taste self-check

- The caller allocation and helper capacity are the same value.
- The proof follows the helper's cursor invariant instead of trusting the
  returned length alone.
- The helper's indirect object traversal is not treated as a kernel source
  selection primitive.
- No `kwrite` path was demonstrated.
- MiPhone was not contacted, installed to, flashed, restored, updated,
  rebooted, or moved into recovery.

## 3. Suggestions for improvement

1. Recheck the remaining four allocator-resolved unknown relations for the
   same capacity-preserving helper patterns.
2. Keep callback-returned lengths open until the callback contract provides an
   equivalent capacity proof.
3. Keep the 513 non-resolved source rows open until their allocator identity
   and size flow are recovered independently.

