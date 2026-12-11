<!--
[INPUT]: pinned 24A446 and 24B156 decompressed kernelcaches, the
        request-table body/caller census, LC_FUNCTION_STARTS, and the
        direct-branch caller index.
[OUTPUT]: records the final direct-call provenance for the one request-table
          caller that loads its index from an internal entry field.
[POS]: host-only defensive follow-up to the IPC request-table lead. It closes
       only the reviewed direct-call index provenance. It does not build a
       trigger, run MiPhone, or establish kread or kwrite.
-->

# IPC request-table remaining-caller recheck — direct index provenance

Date: 2026-11-27  
Scope: host-only static analysis. No device I/O, installation, reboot,
firmware operation, trigger construction, or exploit development was used.

## Build-pinned targets

| Build | Kernel image | Request-table routine | Remaining caller | SHA-256 |
|---|---|---:|---:|---|
| 24A446 / iOS 27.0.1 | `lab/kc/kernel-24A446.decompressed` | `0xfffffff00a215050` | `0xfffffff00a239b64` | `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71` |
| 24B156 / iOS 27.2.1 | `.analysis/27.2.1_24B156/kernel-24B156.decompressed` | `0xfffffff00a255120` | `0xfffffff00a279dbc` | `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4` |

## Direct-call census

The earlier 13-caller census identified one caller that loads the request
index from `[entry + 0x18]`. A fresh direct-branch index finds exactly four
direct callers of that enclosing function in each image:

| Build | Direct callers | Function offsets |
|---|---|---|
| 24A446 | `0xfffffff00a22bdec`, `0xfffffff00a22be00`, `0xfffffff00a22c45c`, `0xfffffff00a22c69c` | `+0x320`, `+0x334`, `+0x284`, `+0x1e4` |
| 24B156 | `0xfffffff00a26bf94`, `0xfffffff00a26bfa8`, `0xfffffff00a26c604`, `0xfffffff00a26c844` | `+0x320`, `+0x334`, `+0x284`, `+0x1e4` |

The A/B function shapes are the same after relocation. The direct-branch
index found no additional direct caller for the remaining function.

## Register provenance at every reviewed call

The callsite register setup is explicit in both images:

| Call pair | Index setup immediately before the call | Destination argument |
|---|---|---|
| A `0xfffffff00a22bdec` / B `0xfffffff00a26bf94` | `mov w0, #0` | stack record at `sp + 0x20` |
| A `0xfffffff00a22be00` / B `0xfffffff00a26bfa8` | `mov w0, #1` | stack record at `sp + 0x20` |
| A `0xfffffff00a22c45c` / B `0xfffffff00a26c604` | `mov w0, #0` | stack record at `sp + 0x30` |
| A `0xfffffff00a22c69c` / B `0xfffffff00a26c844` | `mov w0, #0` | stack record at `sp + 0x20` |

In the remaining function, the value becomes the table selector through
`add x25, x8, w20, uxtw #4`. The four direct callers therefore select only
table entries 0 or 1. They do not pass a syscall argument, Mach message
field, user pointer, or caller-derived arbitrary index into this path.

## Impact boundary

The 24A446 routine still has a real discarded-bounds-result and
pre-check-pointer store sequence. The 24B156 routine adds a checked-span
reject path, uses the checked pointer, and fail-stops on invalid internal
state. This recheck closes only the remaining direct-call provenance question
for the one `+0x18` internal-entry path.

| Question | Verdict |
|---|---|
| Is the 24A446 old-build bounds/write mismatch real? | **Confirmed static defect** |
| Is the reviewed remaining caller's index app-controlled? | **Clean negative for all four direct callers in both builds** |
| Is an app-controlled out-of-range index demonstrated? | **No** |
| Is an arbitrary kernel destination demonstrated? | **No** |
| Is `kread` or `kwrite` demonstrated? | **No** |

Final classification: **the remaining direct-call provenance residual is
closed at the reviewed boundary. The IPC family remains a real old-build
kernel OOB-write-shaped defect with no demonstrated app-controlled producer,
arbitrary destination, kread, or kwrite.** Indirect function-pointer reach or
unmodeled state corruption is outside this direct-call closure.

## Reproduction evidence

- `python3 ../lab/kc/ipc_port_callers.py` — A-side 13-caller census.
- `bl_callers.index()` over both pinned images — four direct callers of the
  remaining function per build.
- `python3 ../lab/kc/va_disasm.py` — exact ARM64 instruction windows at all
  eight build-specific callsites.
- `sh ../lab/verify_inputs.sh` — pinned artifact gate passed.
- MiPhone was not contacted and no iOS image was flashed.
