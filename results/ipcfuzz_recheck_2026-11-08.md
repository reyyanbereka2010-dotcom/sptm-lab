# IPC request-table notification recheck — 2026-11-08

Device: iPhone14,6 / A15 t8110 / iOS 27.0.1 / build 24A446.

## Static IPSW check

The 24A446 kernelcache contains the request-table writer family identified by
the earlier audit:

```text
ipc_port_request_alloc    0xfffffff00a21475c
ipc_port_request_sparm    0xfffffff00a214eac
ipc_port_request_type     0xfffffff00a214fe4
ipc_port_request_cancel   0xfffffff00a215050
```

The Ghidra/capstone review shows that these routines compute a request-table
entry from the port's encoded request index, load or update the entry, and
write the request word or pointer. The unchecked-looking store is therefore a
credible static corruption sink, but it requires a stale or out-of-range
`ie_request` value to have been produced upstream. The inspection did not find
a direct userspace address/value write primitive in these functions.

## Live recheck

The repository helper was run as:

```text
ipcfuzz 12000 6
```

Observed output:

```text
sequential DEAD_NAME: live=256/256
replace-storm rounds=1152 on 24 ports
destroy-race pool=30 ports
race: joined (8s cap)
kern_return histogram (13470 calls): kr=0 count=13468; kr=0xf count=2
survived=yes
```

The post-run identity remained `uid=501(mobile) euid=501(mobile) gid=501(mobile)`.
No kernel abort, malformed-index signal, kernel read/write, credential
mutation, or uid-0 transition was observed.

## Verdict

This is another negative reachability result for the IPC request-table lead.
The static sink remains the only unclosed instruction-level kernel-write shape
in the current audit, but this campaign did not produce the required bad
request index and did not yield uid 0.
