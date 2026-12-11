/**
 * [INPUT]: depends on the hash-pinned 24A446 and 24B156 kernelcaches; depends on va_disasm.py and the csel residual ledger
 * [OUTPUT]: provides a paired row-11 source-initialization, frame-coordinate, and selected-length verdict for the G5 copyout audit
 * [POS]: host-only scoped clean-negative receipt; it does not establish destination provenance, application reachability, or arbitrary kernel R/W
 */

# Copyout `csel` row 11 recheck

This report rechecks the paired residual at A446
`0xfffffff00a6a0868` and B156 `0xfffffff00a6e348c`. It covers the reported
stack movement, source initialization, frame-relative coordinate, and
selected-length questions. It does not claim an arbitrary kernel read or
write.

## Pinned inputs

- 24A446 kernel SHA-256: `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71`
- 24B156 kernel SHA-256: `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4`
- Disassembler: `lab/kc/va_disasm.py`
- Device activity: none

## Function and frame

The recovered entry-based function intervals are:

| Build | Function interval | Frame setup | Source coordinate |
|---|---|---|---|
| A446 | `[0xfffffff00a6a05cc, 0xfffffff00a6a0e14)` | `stp ... [sp, #-0x60]!`; `sub sp, sp, #0x200` | `sp+0x1c` |
| B156 | `[0xfffffff00a6e31f0, 0xfffffff00a6e3a38)` | `stp ... [sp, #-0x60]!`; `sub sp, sp, #0x200` | `sp+0x1c` |

The reported `add sp, sp, #0x200` occurs in the early-return epilogue in
each build. It restores the frame and returns before the row-11 sink. No
stack-pointer adjustment occurs on the recovered paths that reach the sink.

## Source initialization

A446 stores zero to the source slot at function entry:

```text
0xfffffff00a6a0628  str wzr, [sp, #0x1c]
```

Additional reachable value stores occur at `0xfffffff00a6a0798`,
`0xfffffff00a6a07e4`, and `0xfffffff00a6a0828`. The entry zero store
dominates the row-11 sink at `0xfffffff00a6a0868`.

B156 has the equivalent entry store:

```text
0xfffffff00a6e324c  str wzr, [sp, #0x1c]
```

Additional reachable value stores occur at `0xfffffff00a6e33bc`,
`0xfffffff00a6e3408`, and `0xfffffff00a6e344c`. The entry zero store
dominates the row-11 sink at `0xfffffff00a6e348c`.

## Selected length and sink

Both builds use the same unsigned cap:

```text
ldr  x8, [x1, #0x18]
mov  w9, #4
cmp  x8, #4
csel x2, x8, x9, lo
str  x2, [x1, #0x18]
```

Thus `0 <= x2 <= 4`. A zero original length and a null destination return
before the sink.

The A446 sink is:

```text
0xfffffff00a6a0860  add x0, sp, #0x1c
0xfffffff00a6a0864  mov x1, x8
0xfffffff00a6a0868  bl  0xfffffff00a3ada3c
```

The B156 sink is:

```text
0xfffffff00a6e3484  add x0, sp, #0x1c
0xfffffff00a6e3488  mov x1, x8
0xfffffff00a6e348c  bl  0xfffffff00a3ee690
```

## Verdict

This row is a **scoped clean negative** for the reported stack movement,
uninitialized stack disclosure, and source over-read. The warning belongs to
an early-return epilogue. The sink-reaching paths keep `sp+0x1c` stable,
initialize the slot at entry, and cap the selected length at four bytes.

Destination provenance, caller reachability, object lifetime, and the wider
copyout contract remain separate questions. This recheck provides no
arbitrary `kread`, arbitrary `kwrite`, or kernel-R/W evidence.

