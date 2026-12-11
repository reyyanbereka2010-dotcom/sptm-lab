# G5 `copyin` immediate-destination recheck — five exact rows closed (2026-11-23)

<!--
[INPUT]: depends on the pinned 24A446 decompressed kernelcache, the G5
        `copyin` census, and direct ARM64e disassembly at the five rows
        classified as `x1=imm`.
[OUTPUT]: records the destination arithmetic and allocation bounds for the
          five exact rows. It separates internal-buffer writes from an
          attacker-selected kernel destination.
[POS]: host-only continuation record for the kern-rw write-side census. It
       does not close the remaining `copyin` sites or establish arbitrary
       `kwrite`.
-->

Date: 2026-11-23  
Kernel: iOS 27.0.1 / `24A446`, `lab/kc/kernel-24A446.decompressed`  
Scope: host-only, read-only static analysis. No device action.

## Question

Do any of the five `copyin` rows classified by the structural tracer as
`x1=imm` write to a caller-selected kernel address or escape the internal
allocation that supplies the destination?

## Exact rows

| Copyin site | Destination proof | Length and bound | Verdict |
|---|---|---|---|
| `0xfffffff00a20cd44` in `0xfffffff00a20c934` | `n` is loaded as a 32-bit count. The function allocates `8*n` bytes at `x24`, then computes `x1 = x24 + 4*n` after the canonical-address guards. | `x2 = 4*n`. The write ends at `x24 + 8*n`, which is the allocation end. The zero-count branch skips the copy. | Clean static negative for caller-selected destination and an undersized internal range at this row. |
| `0xfffffff00a7322a4` in `0xfffffff00a7320c8` | The function first sums each record's `+0x88` length into `x21`, rejects carry with `adds`/`b.hs`, and allocates `x21` bytes. Each destination is `x22 + x25`, where `x25` is the checked prefix sum. | `x2` is the same record `+0x88` length used in the total. The loop advances `x25` by that same length, so every copy stays within the summed allocation. | Clean static negative for caller-selected destination and an undersized internal range at this row. |
| `0xfffffff00a790a1c` in `0xfffffff00a790844` | `x16` is authenticated from the internal buffer pointer at `x21`; `x1 = x16 + 4*n`. The count-derived `n` is clamped against the object limit and the internal capacity check requires at least `12*n` bytes. | `x2 = 4*n`. The destination interval is the first `4*n`-byte segment of the checked `12*n`-byte internal region. | Clean static negative for caller-selected destination and an undersized internal range at this row. |
| `0xfffffff00a790a68` in `0xfffffff00a790844` | The same authenticated internal buffer supplies `x16`; `x1 = x16 + 8*n` after the same count and capacity gates. | `x2 = 4*n`. The destination interval ends at `x16 + 12*n`, exactly the checked capacity boundary. | Clean static negative for caller-selected destination and an undersized internal range at this row. |
| `0xfffffff00a7d09e8` in `0xfffffff00a7d0784` | `x16` is authenticated from the object returned by `0xfffffff00a75e7a4`. On the reuse path, the stored capacity at `object+0x10` is checked against the requested count. On the allocate path, the helper allocates `16*count` bytes and stores the same count in the object. | `x2` is `count << 3` or `count << 4`, depending on the internal mode flag. The maximum is `16*count`, matching the helper allocation; `count <= 0x400`. | Clean static negative for caller-selected destination and an undersized internal range at this row. |

The `x1=imm` classification is a taint-tool artifact. In every exact row,
the final destination is an allocated, object-owned, or authenticated
internal buffer. The source in `x0` can carry user data, but `copyin` writes
that data into the bounded internal destination described above. None of the
five rows accepts a raw caller-supplied kernel address as `x1`.

## Classification

This is a **clean static negative for the five exact `x1=imm` rows**. It is
not a negative for the other 415 `copyin` sites, the 371 sites outside the
allocator-resolved subset, or unresolved indirect reachability. No device
test is justified by these rows.

```text
copyin immediate-destination suspect: NONE
arbitrary kwrite: NOT DEMONSTRATED
device status: NOT CONTACTED; MiPhone unavailable
```

