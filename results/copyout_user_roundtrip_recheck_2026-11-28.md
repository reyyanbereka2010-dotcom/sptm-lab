<!--
[INPUT]: pinned 24A446 and 24B156 kernelcaches; the path-coverage residual
        rows for A 0xfffffff00a3dcdbc and B 0xfffffff00a41dbd0; exact ARM64
        disassembly from lab/kc/dis_va.py.
[OUTPUT]: a scoped source, length, and destination classification for the
          reviewed bounded user-buffer round-trip path.
[POS]: host-only evidence record for one copyout residual pair. It closes only
       the reviewed direct sink boundary and does not close the aggregate
       copyout residual set.
-->

# Copyout user-round-trip recheck — 24A446 versus 24B156

Date: 2026-11-28  
Mode: host-only static review; no MiPhone I/O  
Scope: one path-coverage residual pair

## Verdict

**Scoped clean negative for the reviewed source, length, and destination
boundary.** The function caps the input length at `0x100`, clears a contiguous
`0x100`-byte stack buffer, fills that buffer through the internal helper loop,
and calls the copyout endpoint with the stack buffer as the source and the
caller-provided pointer as the userspace destination. The reviewed path does
not select a kernel destination, expose a caller-selected kernel source, or
demonstrate arbitrary kernel read/write.

The aggregate copyout path-coverage residual set remains OPEN for other rows,
indirect providers, allocation capacity, and caller reachability.

## Pinned pair

| Build | Function start | Copyout endpoint | Kernel SHA-256 |
|---|---:|---:|---|
| 24A446 | `0xfffffff00a3dcdbc` | `0xfffffff00a3ada3c` | `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71` |
| 24B156 | `0xfffffff00a41dbd0` | `0xfffffff00a3ee690` | `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4` |

## Evidence

The paired functions have the same relevant shape in both builds:

1. Load the input length from `[x1, #8]` into `x19`.
2. Reject values greater than `0x100`.
3. Clear the complete stack interval `[sp, sp+0x100)`.
4. Load the external pointer from `[x1]` into `x20`.
5. Process the bounded length in chunks no larger than `0x100`, with the
   internal helper receiving the stack buffer as its destination.
6. Call the copyout endpoint with `x0 = sp`, `x1 = x20`, and `x2 = x19`.

The final call therefore has the following direct contract:

| Argument | Observed value | Boundary |
|---|---|---|
| source | `sp` | kernel-local, contiguous, zero-initialized buffer |
| destination | `x20` | caller-provided userspace pointer passed to copyout |
| length | `x19` | unsigned value checked against `0x100` |

The post-copyout code performs stack-canary validation and returns. No later
store uses the caller pointer as a kernel address in the reviewed function.

## Limits

This result does not prove the identity or safety of every authenticated helper
called before the final copyout. It closes only the direct source/length and
destination question for this function pair. The remaining path-coverage rows,
indirect control-flow edges, provider contracts, and the aggregate kernel-R/W
question remain separate.

No device test, exploit construction, payload, or file-system change was used.

