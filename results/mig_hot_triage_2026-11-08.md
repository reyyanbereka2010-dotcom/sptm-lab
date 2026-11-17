# MIG hot-store triage — 24A446 (2026-11-08)

## Scope

The MIG audit reported 4,301 register-indexed stores in the depth-limited
closure from the task, thread, mach-vm, mach-host, and related server-routine
tables. The first-ranked rows were traced back to their server-routine roots
using the repository's direct-call graph.

## Results

| Store function | Root | Message | Finding |
|---|---|---:|---|
| `0xfffffff00a242498` | `thread_act_server_routine` | 3613 (`thread_set_exception_ports`) | `x21` indexes a local stack table. The loop advances from 1 through the fixed exception-mask width and stops at `0x1d4`; it is not a kernel-object write primitive. |
| `0xfffffff00a23e42c` | `thread_act_server_routine` | 3600 (`thread_swap_exception_ports`) | `x28` indexes a local stack table. The loop counter is initialized to 1 and bounded by `0xc`; the flagged stores are stack writes. |
| `0xfffffff00a31f7f8` | `mach_host_server_routine` | 204 (`host_processor_info`) | The store is in an internal host-info path. The caller constrains the flavor to the supported range, and the target validates the table entry and metadata before the indexed store. No user-controlled arbitrary base/value pair is exposed. |
| `0xfffffff00a25a6a0` | `thread_act_server_routine` | 3607 (`thread_abort`) | The indexed base is a per-thread kernel table and the first index is the current CPU slot; the second argument is passed as a constant state value by the reachable callers. It is not supplied by the MIG request. |

The remaining top-ranked rows were either bounded tables, stack/local buffers,
or paths outside the app-reachable server routines. The report's static
`arg:` label is therefore a taint candidate, not proof of an attacker-sized
index.

## Device check

The separately identified IPC request-table writer family was re-run on the
connected A15 device:

```text
ipcfuzz 12000 6
KERN_SUCCESS=13468/13470
survived=yes
uid=501(mobile) euid=501(mobile) gid=501(mobile)
```

No malformed request index, panic, helper loss, uid transition, or kernel
write was observed. The IPC result is documented in
`results/ipcfuzz_recheck_2026-11-08.md`.

## Verdict

This MIG pass did not produce a verified kernel write primitive or a path to
uid 0 on 24A446. The connected helper remains uid 501.
