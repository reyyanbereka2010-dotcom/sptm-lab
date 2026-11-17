# IPC request-table race — fresh-table MiPhone recheck

Device: iPhone14,6 / A15 / iOS 27.0.1 / build 24A446 / helper uid 501.

## Starting state

The helper had just been relaunched, so the IPC entry table was small rather
than left at the size from an earlier campaign:

```text
table_size=256 in_use=177 headroom=79
```

The readiness check reported `kread backend: NONE`, `kwrite backend: NONE`,
and uid/euid/gid `501/501/501`.

## Live run

Command:

```text
ipc1race 30 6
```

The corrected harness crossed 44 entry-table growth windows and completed the
30-second cap:

```text
entry-table grows completed=44 rounds=496 final_size=34133
alloc: ok=10045121 fail=0
notify: register_ok=1614104 cancel_ok=1596402
sparm: arm_rounds=25269 {0x10000004:25269}
kern_return histogram (1639943 notify calls):
  kr=0 count=1639373
  kr=0xf count=570
survived=yes
```

No A-side panic, helper loss, device reset, privileged return, or unexpected
kernel return was observed. The post-run identity remained uid/euid/gid
`501/501/501`; the readiness check still reported both KRW backends as
`NONE`, and `/var/root` remained denied.

## Verdict

This is a second completed negative run, starting from a fresh low-capacity
IPC table and independently driving repeated table growth. It weakens the
stale-index race hypothesis but does not prove the A-side request-table
consumer impossible: the invalid `ie_request` producer is still unpinned.
It does not produce a kernel read/write primitive or uid 0.
