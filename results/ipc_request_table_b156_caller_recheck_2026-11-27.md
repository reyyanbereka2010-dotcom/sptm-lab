<!--
[INPUT]: pinned 24A446 and 24B156 decompressed kernelcaches, the earlier
        IPC request-table write-shape report, and a complete direct-call census.
[OUTPUT]: build-pinned body comparison and caller-index provenance for the
          request-table routine, with separate old-build defect and reachability
          verdicts.
[POS]: host-only defensive follow-up to the CVE-2026-112507/request-table
       lead. It does not build a trigger, run MiPhone, or establish kread or
       kwrite.
-->

# IPC request-table bounds recheck — 24A446 versus 24B156

Date: 2026-11-27  
Scope: host-only static analysis. No device I/O, installation, reboot,
firmware operation, trigger construction, or exploit development was used.

## Build-pinned targets

| Build | Kernel image | Target routine | SHA-256 |
|---|---|---:|---|
| 24A446 / iOS 27.0.1 | `lab/kc/kernel-24A446.decompressed` | `0xfffffff00a215050` | `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71` |
| 24B156 / iOS 27.2.1 | `.analysis/27.2.1_24B156/kernel-24B156.decompressed` | `0xfffffff00a255120` | `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4` |

## Body comparison

The 24A446 routine computes the table extent in `x9`, computes the selected
entry in `x12`, and performs the comparison at `0xfffffff00a2150dc`.
The comparison result is written to `x10`, but the following load and stores
still use `x12`:

| 24A446 instruction | Role |
|---:|---|
| `0xfffffff00a2150dc` | compare selected offset with table extent |
| `0xfffffff00a2150e0` | discard result into `x10` |
| `0xfffffff00a2150e0`–`0xfffffff00a215110` | load and update through the pre-check `x12` address |

This is a real old-build bounds-check/write-shape defect in the routine. It
does not, by itself, prove that an app can supply an out-of-range index.

The 24B156 routine changes the sequence before the table access:

| 24B156 instruction | Role |
|---:|---|
| `0xfffffff00a255174` | compute the selected entry span |
| `0xfffffff00a25517c` | compare the span with the table extent |
| `0xfffffff00a255180` | reject an oversized span with `b.hi` |
| `0xfffffff00a25519c` | reject a null selected address before the load |
| `0xfffffff00a2551a0`–`0xfffffff00a2551d0` | load and update through the checked `x9` address |
| `0xfffffff00a2551e4`–`0xfffffff00a2551ec` | fail-stop assertion for an invalid internal state |

The B-side stores therefore use the checked pointer, and the invalid path does
not continue to the table load.

## Complete direct-caller census

Both images contain 13 direct calls to the routine. Twelve callers use the
same state-field pattern: load a word from an internal object field at offset
`+0xc`, skip when it is zero, clear the field, and call the routine with the
object as `x0`. The A/B callsite sets are:

| Build | Twelve state-field callsites | Remaining callsite |
|---|---|---|
| 24A446 | `0xfffffff00a21b984`, `0xfffffff00a21bfd8`, `0xfffffff00a21c20c`, `0xfffffff00a21c5c4`, `0xfffffff00a21c850`, `0xfffffff00a21cc78`, `0xfffffff00a21ce50`, `0xfffffff00a21cfec`, `0xfffffff00a21d494`, `0xfffffff00a21dd90`, `0xfffffff00a21de04`, `0xfffffff00a21df20` | `0xfffffff00a239bf8` |
| 24B156 | `0xfffffff00a25bb2c`, `0xfffffff00a25c180`, `0xfffffff00a25c3b4`, `0xfffffff00a25c76c`, `0xfffffff00a25c9f8`, `0xfffffff00a25ce20`, `0xfffffff00a25cff8`, `0xfffffff00a25d194`, `0xfffffff00a25d63c`, `0xfffffff00a25df38`, `0xfffffff00a25dfac`, `0xfffffff00a25e0c8` | `0xfffffff00a279e50` |

The remaining caller loads the index word from an internal entry field at
`[x22,#0x18]`. Its surrounding code derives `x22` from an authenticated
request-table entry. The local window does not prove the field's complete
range or whether any user-controlled port-name state can reach it. This is an
OPEN provenance question, not evidence of caller-controlled corruption.

## Reachability boundary

The 12 state-field callers all show the same local zero guard and clear-before-
call behavior. The single `+0x18` caller remains unresolved at the source
contract. In every caller, the target routine derives its destination from the
port's authenticated IPC table; no caller passes an arbitrary kernel address
or an arbitrary destination pointer.

The prior device IPC matrix exercised notify, registration, cancellation, and
growth schedules without producing an out-of-range index, kernel mutation
oracle, panic, or privilege transition. Those schedules are exact-schedule
clean negatives only; they do not close the unresolved `+0x18` provenance.

## Verdict

| Question | Verdict |
|---|---|
| Is the 24A446 pre-check/store mismatch real? | **Confirmed static defect** |
| Does 24B156 route the invalid-span case away from the table access? | **Confirmed static fix** |
| Are all 13 caller indexes proven app-controlled? | **No; 12 are internal state fields, 1 remains unresolved** |
| Is an app-controlled out-of-range index demonstrated? | **No** |
| Is an arbitrary kernel destination demonstrated? | **No** |
| Is `kread` or `kwrite` demonstrated? | **No** |

Final classification: **real old-build kernel OOB-write-shaped defect with
unresolved producer control, not a demonstrated arbitrary kernel write**.

## Tooling boundary

The current campaign readiness check passed with `otool` available and the
pinned 24A446/24B156 artifacts valid. The analysis used the local
VA-accurate ARM64 disassembler and direct-call census. No device operation was
performed.
