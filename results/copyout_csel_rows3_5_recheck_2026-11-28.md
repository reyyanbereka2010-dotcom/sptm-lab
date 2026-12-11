/**
 * [INPUT]: depends on the hash-pinned 24A446 and 24B156 kernelcaches; depends on va_disasm.py and the csel residual ledger
 * [OUTPUT]: provides paired rows 3–5 source-initialization, frame-coordinate, and selected-length verdicts for the G5 copyout audit
 * [POS]: host-only scoped clean-negative receipt; it does not establish destination provenance, application reachability, or arbitrary kernel R/W
 */

# Copyout `csel` rows 3–5 recheck

This report rechecks the following paired residuals:

| Row | A446 | B156 | Source | Maximum length |
|---:|---|---|---|---:|
| 3 | `0xfffffff00a5ec2b4` | `0xfffffff00a62ef8c` | `sp+0xc` | `4` |
| 4 | `0xfffffff00a5ef9c8` | `0xfffffff00a6326a0` | `sp+0xc` | `4` |
| 5 | `0xfffffff00a630f88` | `0xfffffff00a673c3c` | `sp+0xc` | `4` |

The review covers source initialization, frame-relative coordinate stability,
and the selected-length bound. It does not claim an arbitrary kernel read or
write.

## Pinned inputs

- 24A446 kernel SHA-256: `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71`
- 24B156 kernel SHA-256: `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4`
- Disassembler: `lab/kc/va_disasm.py`
- Device activity: none

## Row 3

The A446 function begins at `0xfffffff00a5ebb10` with `sub sp, sp, #0x80`.
The B156 counterpart begins at `0xfffffff00a62e7e8` with the same frame
size. The copyout paths do not cross a later `add sp, sp, #0x80`, so
`sp+0xc` remains a stable frame-relative source coordinate.

Both builds zero `sp+0xc` at function entry. A later dispatch can skip a
value assignment, but it cannot skip the entry initialization. The selected
length sequence is `ldr` / `mov #4` / `cmp` / `csel`, giving an unsigned
maximum of four bytes.

## Row 4

The A446 function begins at `0xfffffff00a5ef7e8` with `sub sp, sp, #0x30`.
The B156 counterpart begins at `0xfffffff00a6324c0` with the same frame
size. No stack restoration occurs before either sink, so `sp+0xc` remains
stable.

Both builds zero `sp+0xc` at entry and write the branch-specific value before
the copyout path. No recovered intra-function indirect edge reaches the sink
without the initialized slot. The selected length is capped at four bytes in
both builds.

## Row 5

The A446 function begins at `0xfffffff00a630e0c` with `sub sp, sp, #0x60`.
The B156 counterpart begins at `0xfffffff00a673ac0` with the same frame size.
The sink does not cross a stack restoration, so `sp+0xc` remains stable.

Both builds zero `sp+0xc` at entry and then write the branch-specific value
before the copyout. No intra-function indirect branch reaches the sink before
that source initialization. The selected length is capped at four bytes.

## Verdicts

| Row | Verdict |
|---:|---|
| 3 | **Scoped clean negative** for source initialization, frame stability, and length |
| 4 | **Scoped clean negative** for source initialization, frame stability, and length |
| 5 | **Scoped clean negative** for source initialization, frame stability, and length |

Destination ownership, external mid-function entry, caller reachability,
object lifetime, and the wider copyout contract remain separate questions.
These rows provide no arbitrary `kread`, arbitrary `kwrite`, or kernel-R/W
evidence.

