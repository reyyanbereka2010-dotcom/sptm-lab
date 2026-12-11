<!--
[INPUT]: hash-pinned 24A446 and 24B156 kernelcaches, the generated copyout
        residual-row ledger, and direct VA disassembly at the paired residual
        functions.
[OUTPUT]: build-specific proof of source initialization and count-derived length
          for one 24A446/24B156 variable-length copyout pair.
[POS]: host-only follow-up to the exhaustive copyout residual audit. It closes
       only the exact source-and-length question for this pair and preserves
       all other residual rows as OPEN.
-->

# Copyout residual count-bound recheck — 24A446 versus 24B156

Date: 2026-11-27  
Scope: host-only static analysis. No MiPhone I/O, installation, firmware
operation, or trigger construction was performed.

## 1. Selected residual

The generated residual ledger classified these paired sites as
`undecidable-length` because the final copy length is formed as `x8 << 2`:

| Build | Function | Copyout site | Copyout endpoint | Source | Length form |
|---|---:|---:|---:|---|---|
| 24A446 | `0xfffffff00a223db0` | `0xfffffff00a223eb4` | `0xfffffff00a3ada3c` | `sp + 0x40` | `x8 << 2` |
| 24B156 | `0xfffffff00a263f58` | `0xfffffff00a26405c` | `0xfffffff00a3ee690` | `sp + 0x40` | `x8 << 2` |

The two functions have 91 instructions each and preserve the same relevant
source and count contract after relocation.

## 2. Source and length proof

Both builds perform the same sequence:

1. Zero the four-byte count slot at `sp + 0x3c`.
2. Zero the complete source interval beginning at `sp + 0x40` with two 32-byte
   stores and one final four-byte store. The initialized interval is 68 bytes,
   `[sp + 0x40, sp + 0x84)`.
3. Copy four bytes into the count slot.
4. Clamp a count of `0x12` or greater to `0x11`.
5. Skip the variable copyout when the count is zero.
6. Compute the copy length as `count * 4`.
7. Copy from `sp + 0x40` with that length.

Therefore the active length range is `1..0x11 * 4`, or `1..0x44` bytes. The
maximum copy length equals the initialized source capacity. The disassembly
does not show a source over-read or an uninitialized stack disclosure at this
pair.

## 3. Verdict boundary

| Question | Result |
|---|---|
| Source interval initialized before copyout | **CLEAN NEGATIVE** for this pair |
| Length bounded by source capacity | **CLEAN NEGATIVE** for this pair |
| Source over-read or uninitialized stack disclosure | **Not present in this pair** |
| Kernel read/write primitive | **Not demonstrated** |
| Other residual rows | **OPEN** and unchanged |

This receipt closes only the exact source-initialization and count-bound
question. It does not alter the generated residual counters, which continue to
preserve every `sp-moved` and `undecidable-length` row until each row receives
its own evidence.

## 4. Reproduction

```sh
python3 lab/kc/va_disasm.py lab/kc/kernel-24A446.decompressed \
  0xfffffff00a223db0 91
python3 lab/kc/va_disasm.py \
  .analysis/27.2.1_24B156/kernel-24B156.decompressed \
  0xfffffff00a263f58 91
```

The paired build hashes are the ones recorded in
`results/copyout_residual_rows_2026-11-27.json`.

