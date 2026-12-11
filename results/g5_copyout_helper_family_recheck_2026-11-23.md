<!--
[INPUT]: depends on the pinned 24A446 decompressed kernelcache, the G5
        `copyout` census, the matching 27.0 KDK symbols, and the direct
        caller/source traces for the helper blocks in this report.
[OUTPUT]: records four new exact source-provenance negatives, one previously
          closed row re-confirmation, and one indirect-entry row that remains
          open.
[POS]: host-only source-provenance receipt for the G5 copyout continuation.
      It does not convert a bounded output path into arbitrary kread or
      kwrite, and it does not claim indirect reachability is closed.
-->

# G5 copyout helper-family source recheck — 24A446 — 2026-11-23

## 1. Core implementation

This is a host-only ARM64e recheck of six exact rows in the 24A446 `copyout`
census. The target wrapper is `0xfffffff00a3ada3c`. The work used the
decompressed kernel at
`/path/to/sptm-lab/lab/kc/kernel-24A446.decompressed` and the
matching 27.0 KDK symbol map. No device action was performed.

The result is four new clean source-provenance negatives, one re-confirmed
negative, and one unresolved indirect-entry row. No row produced an
attacker-selected kernel address, an attacker-selected kernel value, or an
arbitrary kernel read/write primitive.

### `a7c654c`: direct callers prove a kernel-owned source

The block at `0xfffffff00a7c6510` clamps the requested length in `x2` to the
capacity at `[x0 + 0x18]`, stores the clamped value, and rejects a null output
destination at `[x0 + 0x10]`. Its normal branch moves the caller's `x1` into
`copyout`'s kernel-source register and the checked destination into its user
destination register. The special branch checks pointer addition before the
internal copy path.

The exact `copyout` row is `0xfffffff00a7c654c`. The image has 24 direct
`b`/`bl` callers:

```text
a53bf5c a5c6f80 a5dcdf4 a5ec268 a5ec2fc
a61ef48 a61f99c a61f9d0 a61fa6c a61fbe4
a654a40 a695eb0 a6961f8 a69627c a6a0de4
a729c80 a7c6de0 a7d7690 a833d08 a834378
a834c70 a84d728 a87dd20 a87e124
```

The 23 callers other than `a729c80` pass stack data, a fixed or span-checked
internal buffer, an allocator-owned buffer, or zero length. The extended trace
of `a729c80` removes the one apparent argument-source ambiguity. In its
enclosing control path, `a729a2c` or `a729ad4` calls the structural
`kalloc_type_impl` at `0xfffffff00a244988` with a size no larger than
`0x4000000`, stores the returned pointer in `x22`, checks the requested output
length against the allocation end, and reaches `a7c654c` with `x1 = x22`.
The zero and allocation-failure paths do not copy.

This closes `0xfffffff00a7c654c` for the direct caller population. It does not
claim that a future authenticated indirect table entry is reachable.

### `a302be0` and `a302c00`: internal VM-map sources

The rows at `0xfffffff00a302be0` and `0xfffffff00a302c00` are the two
`copyout` branches in `_copyoutmap_with_sec_override`
(`0xfffffff00a302b34`). The helper preserves the caller's source in `x1`,
preserves the destination and length in the following arguments, and only
selects between the current-map and non-current-map security paths.

All three direct callers pass internal sources:

| Caller | Source proof |
|---|---|
| `0xfffffff00a20e070` | `x1` is a PAC-authenticated record/object pointer; the other arguments are an internal record field and saved internal state. |
| `0xfffffff00a30a1c8` | `x1` is the `0x4000` `kalloc_type_impl` result; the length is an offset-plus-length value checked against the allocation span. |
| `0xfffffff00a995588` | `x1` is an internally produced serialized/output buffer; the length is an internal record value. |

No direct caller supplies a raw user pointer or a caller-selected kernel
address as the source. The two exact rows are clean static negatives for
arbitrary source selection.

### `a6ff304`: bounded kernel-debug output

The row at `0xfffffff00a6ff304` is in `_kd_dest_finish_write`. The preceding
helper at `0xfffffff00a6ff2e0` writes an internal source pointer and its length
to the stack. The caller then computes `min([x19], x21)`, where `[x19]` is the
stored destination capacity and `x21` is the helper-produced internal length.
It passes the internal source in `x22` and the caller's user destination in
`x20`. The source is not derived from the user destination or from a raw
kernel address argument.

This is a clean static negative for arbitrary source selection and an
over-length copyout at the exact row.

### `a680850`: prior negative re-confirmed

The row at `0xfffffff00a680850` was already closed by the G5 definition-source
recheck. The surrounding block authenticates the object field at `[x8 + 0x148]`
with `autda`, checks pointer addition, caps the length at `0x20`, and passes
the authenticated field as the kernel source. Its direct callers select exact
descriptor cases before entering the block. This pass re-confirmed the same
bounded-source result and adds no new residual count.

### `a7ea1fc`: indirect-entry row remains open

The row at `0xfffffff00a7ea1fc` is a duplicate clamp-and-copyout block in the
`_sock_inject_data_out` area. It takes its kernel source from the incoming
`x1` argument and has no direct `b`/`bl` callers in the pinned image. The
current chained-fixup data scan also found no decoded non-text pointer
reference to `0xfffffff00a7ea1c0`.

That is not a clean negative. An authenticated function-pointer or table path
was not disproved by this scan. The exact row remains open for later indirect
reachability analysis.

## 2. Taste self-check

- The four new negatives are exact census rows, not a general claim about all
  copyout sites.
- The previously closed `a680850` row is not counted twice.
- The indirect-only `a7ea1fc` row stays open.
- Bounded output is not reported as arbitrary `kread`.
- No `kwrite` path was demonstrated.
- No device test was justified. MiPhone was not contacted, installed to,
  flashed, restored, updated, rebooted, or moved into recovery.

## 3. Suggestions for improvement

1. Resolve authenticated table references for `a7ea1c0` before changing its
   verdict.
2. Continue the same caller-contract method on the remaining `x0=clobber`
   rows, prioritizing indirect calls with user-derived lengths.
3. Keep the allocator-recovery count separate from source-provenance closures.

