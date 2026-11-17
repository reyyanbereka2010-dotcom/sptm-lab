# Kernel IPC allocation bounds recheck — A15 / 24A446 → 24B119

## Verdict

**Internal IPC-table invariant hardening / fail-stop; confidence: High for the
diff, Medium for exploitability.** This adjacent function is a second copyout
and allocation-side bounds check. It does not provide a user-selected index,
destination, pointer disclosure, kread, or kwrite.

## Pair and changed logic

```text
A446  0xfffffff00a203c5c .. 0xfffffff00a203eb4  (150 instructions)
B119  0xfffffff00a243cb0 .. 0xfffffff00a243e44  (101 instructions)
```

A446 walks authenticated IPC-table metadata, derives a 24-byte entry stride,
and uses a zero/invalid selection followed by `ldr w9, [x24, #0xc]` when the
calculated extent exceeds the metadata bound. B119 adds an explicit `umull`
and extent comparison for the outer table, then a second `umull`/comparison for
the nested table before calling the adjacent copyout helper. Invalid metadata
branches to a `brk #0xbffc` assertion path. The new code therefore avoids
using an unchecked derived pointer, but a deliberately corrupted invariant can
still produce a kernel fail-stop; this is not a proof of availability
improvement.

## Reachability

The A446 function has direct callers at `0xfffffff00a2119fc`,
`0xfffffff00a21528c`, and `0xfffffff00a21aae4`. Static syscall reachability
finds the path:

```text
Mach trap 26: mach_reply_port
  0xfffffff00a23f6b0 → 0xfffffff00a215220 → 0xfffffff00a203c5c
```

The local XNU source confirms that `mach_reply_port` is a normal trap that
allocates a port in the caller's IPC space. This makes the subsystem present
and callable by an ordinary process, but the table count, authenticated table
base, and nested metadata are kernel-owned. No user-controlled index or
arbitrary destination reaches the changed stores in the static evidence.

## Device decision and limits

MiPhone was not sent a port-allocation stress or malformed-state campaign.
Those actions would add crash pressure without distinguishing a kernel memory
primitive. The evidence supports an IPC-table hardening finding only:

```text
kread backend: NONE
kwrite backend: NONE
target proof: CLOSED
```
