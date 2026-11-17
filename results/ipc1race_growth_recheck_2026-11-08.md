# IPC request-table grow race recheck — 24A446

Device: iPhone14,6 / A15 / iOS 27.0.1 / build 24A446 / helper uid 501.

## Harness correction

`JBApp/IpcRace1.swift` previously capped each grow burst at 4096 ports. After
an earlier run left the process table at 4778 slots, that cap prevented a new
capacity crossing. The cap was raised to 32768 so the worker can cross the
current table size while remaining bounded. `git diff --check` passed and the
helper rebuilt, installed, and relaunched successfully.

## Live run

Command: `ipc1race 30 6`

```text
table_size=341 in_use=261 headroom=80
entry-table grows completed=43 rounds=462 final_size=34133
alloc: ok=9721301 fail=0
notify: register_ok=1592915 cancel_ok=1576478
sparm: arm_rounds=25253 {0x10000004:25253}
kern_return histogram: kr=0 count=1618168, kr=0xf count=776
survived=yes
```

The run crossed 43 actual entry-table growth windows and completed without a
kernel panic, fail-safe `brk`, helper crash, or device loss. The post-run
identity remained `uid=501 euid=501 gid=501`.

## Verdict

The corrected harness is now driving the suspected `ipc_entry_grow_table`
rescan, but this run did not reproduce the A-side request-table fault and did
not produce a kernel write or uid-0 transition. The producer remains unpinned;
this is a negative oracle result, not proof that the A-side primitive is
impossible.
