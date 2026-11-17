# MIG/syscall output-surface recheck — 24A446

Date: 2026-11-10  
Target: iPhone SE (3rd generation), A15; iOS 27.0.1 / build 24A446  
Scope: static, non-destructive kernel-entry review; no kernel corruption, deliberate crash, credential change, or KRW test.

## Fresh runs

MIG scan:

```text
venv/bin/python lab/kc/mig_audit.py --image lab/kc/kernel-24A446.decompressed --depth 8 --json /tmp/mig_audit_24A446_current.json --verbose
17 server-routine tables parsed
351 resolved routine pointers; 219 in app-reachable subsystems
3314 functions in the depth-8 closure
10913 sink-shaped rows; 9843 heuristic "hot" rows
```

The large hot-row count is a heuristic count, not a vulnerability count. It
includes shared helpers, fixed kernel tables, per-CPU data, bitmap operations,
and stores whose argument provenance is not yet semantically resolved.

Syscall/Mach-trap refresh:

```text
venv/bin/python lab/kc/syscall_surface.py --mach --json /tmp/syscall_surface_24A446_current.json
bsd_syscall_table entries: 558
mach_trap_table entries : 128
A funcs 20878  B funcs 20903
changed-A (mnemonic): 603   (+callee-sig): 1106
reachable from 686 entry points: 6107
changed AND reachable: 365
```

The prior operand-aware A446→B119 comparison remains the controlling result:
zero inserted attacker-indexed stores in the app-reachable changed surface.
The refresh did not alter that result.

## Context checks on the smallest apparent MIG hits

| Site | Static path | What the surrounding code shows | Result |
|---|---|---|---|
| `0xfffffff00a2917c8` | `task_server_routine`, message `0xd5d`, function `0xfffffff00a2913c0` | The flagged write is `str w8, [x2, #0x20]`; the apparent variable offset is materialized immediately as `mov w9, #0x20`. `x2` is the reply/output record, and the preceding values come from fixed task fields. | Fixed-offset output write; not an arbitrary kernel destination. |
| `0xfffffff00a377e30` | `mach_host_server_routine`, message `0xcf`, function `0xfffffff00a377dd0` | The byte-tail write follows `add x2, x0, #1; cmp x2, x22; b.hs`; the copy helper and terminal byte are bounded by the caller-provided capacity. | Bounded string-copy terminator; not an OOB write. |
| `0xfffffff00a232c98` | Shared bitmap/port-space teardown helper | `w1` selects a bitmap level through `clz(w1 | 0x3ff)`, while the base pointers are loaded from the kernel object. The write clears the selected internal bitmap entry; it does not consume a user pointer or user value as the destination. | Internal bitmap bookkeeping; no arbitrary-address/value pair. |
| `0xfffffff00a21475c` / `0xfffffff00a215050` | IPC request-table family | The table index comes from encoded port/object state. The static bounds/register mismatch remains bug-shaped, but no caller path was found where a sandbox argument directly supplies the index or destination. | Hypothesis remains unproven; no KRW primitive. |

## Device decision

No MiPhone run was justified by this pass. The new evidence did not produce a
bounded readback or integrity oracle distinct from the already-run IPC and
syscall campaigns. Repeating those campaigns would add pressure without
resolving the missing condition: an attacker-controlled kernel source or
destination, plus an observable memory-safety effect.

## Verdict

**No new kernel read/write primitive.** The refreshed MIG rows are dominated by
false positives from shared helpers and internal state. The syscall/Mach-trap
surface remains negative for an inserted app-reachable indexed write. The
remaining IPC request-table mismatch is a static lead only; it is not evidence
of kernel R/W, pointer disclosure, UID transition, or credential mutation.
