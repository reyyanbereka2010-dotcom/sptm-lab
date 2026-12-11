<!--
[INPUT]: hash-pinned 24A446 and 24B156 kernelcaches, the residual-row ledger, and the aligned-chunk copyout call sites.
[OUTPUT]: records the stack-source initialization and selected-length recheck for the paired aligned-chunk rows.
[POS]: scoped evidence for the G5 copyout residual campaign; it does not close destination provenance, provider lifetime, or arbitrary kernel R/W.
-->

# G5 copyout aligned-chunk recheck

Date: 2026-11-27  
Scope: iOS 27.0.1 (24A446) versus iOS 27.2.1 (24B156)  
Target: the residual rows at `0xfffffff00a2ce86c` and
`0xfffffff00a30ec74`

## Receipt

| Build | Kernel SHA-256 | Function start | Copyout endpoint |
|---|---|---|---|
| 24A446 | `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71` | `0xfffffff00a2ce64c` | `0xfffffff00a3ada3c` |
| 24B156 | `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4` | `0xfffffff00a30ea54` | `0xfffffff00a3ee690` |

Tool: `../lab/kc/va_disasm.py`, run with the capstone-enabled interpreter.
No device operation, install, reboot, restore, or flash was performed.

## Evidence

The two functions have the same aligned-chunk structure. On the path that
reaches the target copyout, the code first executes:

```text
24A446  0xfffffff00a2ce84c  stp xzr, xzr, [sp, #0x18]
24B156  0xfffffff00a30ec54  stp xzr, xzr, [sp, #0x18]
```

These stores initialize the complete 16-byte source region at `sp+0x18`.
The selected copy length is then formed by:

```text
24A446  0xfffffff00a2ce850  mov w26, #0x10
24A446  0xfffffff00a2ce858  cmp w21, #0x10
24A446  0xfffffff00a2ce85c  csel w22, w21, w26, lo
24A446  0xfffffff00a2ce868  mov x2, x22

24B156  0xfffffff00a30ec58  mov w26, #0x10
24B156  0xfffffff00a30ec60  cmp w21, #0x10
24B156  0xfffffff00a30ec64  csel w22, w21, w26, lo
24B156  0xfffffff00a30ec70  mov x2, x22
```

`w21` is the low four-bit alignment remainder created by
`and w21, w8, #0xf`. Therefore the active copy length is at most 16 bytes
and, on the normal aligned remainder path, at most 15 bytes. The source
capacity is 16 bytes. The subsequent `sub w21, w21, w22` occurs after the
copyout and does not affect the length used by this call.

The call-site mapping is:

| Build | Call site | Source | Length expression |
|---|---:|---|---|
| 24A446 | `0xfffffff00a2ce86c` | `sp+0x18` | `w22`, capped at `0x10` |
| 24B156 | `0xfffffff00a30ec74` | `sp+0x18` | `w22`, capped at `0x10` |

Only the prologue and epilogue change `sp`. The reported residual is not a
stack-coordinate change on the active path to the copyout.

The destination is an output pointer expression derived by the surrounding
helper. This receipt closes only the source initialization and length
capacity question. It does not make a global claim about every caller or
provider contract.

## Verdict

**Scoped clean negative.** The paired rows do not copy beyond the initialized
stack source and do not disclose uninitialized stack bytes. The copyout is a
kernel-to-user operation and is not an arbitrary kernel-memory write. No
`kread` or `kwrite` primitive is present in this row. The remaining copyout
residual ledger stays open.
