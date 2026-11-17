# ANE stateful-gate recheck — 2026-11-08

Target: iPhone14,6 / A15 / iOS 27.0.1 / build 24A446; helper uid 501.

The repo harness was run against both reachable `H1xANELoadBalancer` user-client
types and the two distinct dispatch tables:

```text
aneprog type=1 set=20:1:4,81c:1:4 wait=100
  table-B async selector 2 -> 0xe00002f0; no async completion; zero output
aneprog type=4 set=20:1:4,81c:1:4 wait=100
  table-B async selector 2 -> 0xe00002f0; no async completion; zero output
anecseq type=1 0 2 5
  table-A selector 0 -> 0
  table-A selector 2 -> 0xe00002c2
  table-B selector 5 -> 0xe00002f0
```

`anetype` confirmed the same selector shapes on types 1 and 4. Selector 0
initialises the session successfully, but selector 2 still rejects the exact
`0xd88`/`0xe8` program-create descriptor pair. The asynchronous request path
therefore remains downstream of an uncreated program object; the
`processInputBufferMappingInfo` indexed access was not reached.

The mediated CoreMedia write arm was also tested against the protected
directory `/private/var/root`. The helper's own create was denied with EPERM;
all broker flag variants were refused, and the probe file was not created.

Final authoritative identity after both checks:

```text
uid=501(mobile) euid=501(mobile) gid=501(mobile)
setuid/seteuid/setreuid -> EPERM
task_for_pid(0/1/self) -> 0x5
host_get_special_port -> 0x10000003
```

No kernel R/W, credential mutation, or uid-0 transition was observed.
