<!--
[INPUT]: hash-pinned 24A446 and 24B156 kernelcaches, the residual-row ledger, and the paired copyout call sites.
[OUTPUT]: records the stack-source and length recheck for the paired four-byte counter copyouts.
[POS]: scoped evidence for the G5 copyout residual campaign; it does not close destination provenance, indirect providers, or arbitrary kernel R/W.
-->

# G5 copyout stack-counter recheck

Date: 2026-11-27  
Scope: iOS 27.0.1 (24A446) versus iOS 27.2.1 (24B156)  
Target: the residual rows at `0xfffffff00a224bc0`, `0xfffffff00a224d98`,
`0xfffffff00a264d68`, and `0xfffffff00a264f40`

## Receipt

| Build | Kernel SHA-256 | Function start | Copyout endpoint |
|---|---|---|---|
| 24A446 | `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71` | `0xfffffff00a22486c` | `0xfffffff00a3ada3c` |
| 24B156 | `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4` | `0xfffffff00a264a14` | `0xfffffff00a3ee690` |

Tool: `../lab/kc/va_disasm.py`, run with the capstone-enabled interpreter.
No device operation, install, reboot, restore, or flash was performed.

## Evidence

Both functions allocate a `0x180`-byte frame. At the start of the function,
the instruction pair `stp wzr, w9, [sp, #0x50]` follows `mov w9, #5`.
This initializes the complete four-byte source word at `sp+0x50` to zero.
The later counter update writes a complete 32-bit value with
`str w9, [sp, #0x50]`.

The paired copyout call sites are structurally equivalent:

| Build | Call site | Source | Destination expression | Length |
|---|---:|---|---|---:|
| 24A446 | `0xfffffff00a224bc0` | `sp+0x50` | `[x23+0x8]` | constant `4` |
| 24A446 | `0xfffffff00a224d98` | `sp+0x50` | `[x23+0x8]` | constant `4` |
| 24B156 | `0xfffffff00a264d68` | `sp+0x50` | `[x23+0x8]` | constant `4` |
| 24B156 | `0xfffffff00a264f40` | `sp+0x50` | `[x23+0x8]` | constant `4` |

No active path between the prologue and these calls changes `sp`. The
`sp-moved` marker in the residual ledger points to the epilogue stack restore
at `0xfffffff00a22492c` or `0xfffffff00a264ad8`; that restore is after the
return path and cannot alter the source coordinate used by these calls.

The copyout length is four bytes. The source word is initialized before any
branch that reaches the calls. Therefore the rows do not copy uninitialized
stack bytes or exceed the reviewed source object.

The destination expression remains an input-field contract outside this
receipt. This report does not claim that every surrounding provider or caller
is safe. The copyout primitive itself is a kernel-to-user copy and is not a
caller-selected kernel-memory write.

## Verdict

**Scoped clean negative.** The four rows are closed for uninitialized stack
disclosure and source-length over-read. They do not provide `kread`, `kwrite`,
or an arbitrary kernel-memory destination. The aggregate copyout residual
ledger remains open for the other rows and for unresolved indirect source,
destination, capacity, and lifetime contracts.
