# IOSurface selector-17 field-provenance audit — A15 / 24A446

## Scope

This is a read-only follow-up to the selector-17 lifecycle candidate. It
tracks the 24-byte external input through insertion, teardown, and the
notification consumer to distinguish a stale-object read from an
attacker-selected kernel destination. No device activity, crash pressure,
memory corruption, or credential modification was used.

## Input-to-node flow

The selector-17 handler reaches the insertion routine at
`0xfffffff009c5c1c0`. In that routine:

- the client pointer is the kernel-held `x21` and is stored at `node+0x58`;
- the input's `+0x10` word is copied to `node+0x50`;
- the input's `+0x8` word is used as the list-match key at `node+0x20`;
- the list links at `node+0x0` and `node+0x8` are written only after the
  existing-link consistency checks; and
- the node is allocated by an internal IOSurface allocator and linked under
  the context lock.

Thus the external structure supplies metadata consumed by the notification
logic, but it does not supply the client pointer or an arbitrary node address.

## Consumer flow

The notification consumer at `0xfffffff009c66018` receives the client pointer
from `node+0x58`. Its first client-dependent operation is:

```text
ldr x0, [client, #0xd8]
call internal lock helper
```

It then reads `client+0x108`, `client+0x110`, and `client+0x118`. The helper at
`0xfffffff009c6599c` checks the caller-supplied index against the internal
count at `client+0x110`, checks the computed range and arithmetic, authenticates
the selected entry, and stores the selected internal pointer through its
kernel-local output argument. In the selector-17 consumer that output points
to a stack slot, not to the external input buffer or an address derived from
it.

The consumer's later writeback stores a bounded status/index value through the
async reference supplied by the IOKit framework. No store in this path uses a
field from the 24-byte input as its base register.

## Teardown flow

The 24A446 teardown routine at `0xfffffff009c5c434` removes a matching node
using the node's own forward/back links and then releases the node. Its
write-shaped operations update list links and the context head. They do not
write through the stale client pointer. The 24B119 flag/order change remains
the reason the lifetime candidate exists: insertion is rejected after the
client enters teardown, and teardown marks that state before draining nodes.

## Assessment

This pass strengthens the following distinction:

```text
confirmed: stale client may be dereferenced after a lifecycle race
not shown: attacker-selected kernel destination or arbitrary kernel value
not shown: controlled same-type replacement or arbitrary kread/kwrite
```

The remaining IOSurface question is execution of the stale dereference, not
whether selector-17's 24-byte input already forms a direct kernel write. A
MiPhone run would not resolve this field-provenance question; the existing
bounded selector-17 and observer runs already establish reachability and no
observable corruption. No new device test was justified.

## Verdict

**Reachable kernel UAF/lifecycle candidate; no direct KRW sink in the audited
consumer path.** The current evidence remains `kread backend: NONE`,
`kwrite backend: NONE`, and `uid=501`.
