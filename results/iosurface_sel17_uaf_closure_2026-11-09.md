# IOSurface selector 17 lifecycle-UAF closure — 24A446 vs 24B119

Target: iPhone14,6 / A15 / iOS 27.0.1 / build 24A446.  The comparison
build is iOS 27.2 / 24B119.

## Exact dispatch

The 24A446 IOSurface table-A entry for selector 17 is:

```text
handler: 0xfffffff009c5f9c4
scalar input: 0
struct input: 24 bytes
scalar output: 0
struct output: 0
async: yes
```

The handler requires a non-null async reference, forwards the 24-byte
structure pointer, and branches directly to the notification-list insertion
routine at `0xfffffff009c5c1c0`.

```text
ldr x1, [x2,#0x10]
cbz x1, error
mov x3, x0
ldr x2, [x2,#0x30]
ldr x0, [x0,#0xe8]
b   0xfffffff009c5c1c0
```

The input's `+8` key is paired with the client pointer and stored in a kernel
notification node.  The node also stores the client pointer at `node+0x58`.

## A/B change

The 24A446 insertion routine has no client-state gate.  The 24B119 equivalent
adds this before walking or allocating the notification node:

```text
ldr  x0, [x0,#0x150]
bl   <lock>
ldrb w8, [x21,#0xf1]
tbz  w8, #0, continue
add  w20, w20, #0x1b
b    return_error
```

The 24B119 teardown routine sets the same byte before removing and releasing
the client's notification nodes:

```text
mov  w8, #1
strb w8, [x20,#0xf1]
ldr  x21, [x19,#0x188]
... remove node, release node, continue list walk ...
```

The corresponding 24A446 teardown routine removes and releases the list nodes
but has no `[client+0xf1]` store.  This makes the change a concrete lifecycle
UAF hardening fix, not a table-layout or disassembly artifact.

## Stale-node consumer boundary

The consumer reached by the surface-notification walk is present in both
builds with the same 47-instruction body; only relocated helper addresses and
literal-pool references differ.  It reads the client fields at `+0xd8`,
`+0x108`, `+0x110`, and `+0x118`, checks the derived index against the stored
length, authenticates the selected entry, and emits an async message.  It does
not store through the stale client pointer.  Therefore the confirmed bug class
is a stale-client/UAF read and possible type-confusion boundary; an arbitrary
kernel write still requires a separate heap-reuse or second-stage condition.

## Reachability and live check

The sandboxed helper can open `IOSurfaceRoot` and invoke selector 17 with the
correct async 24-byte shape.  A bounded MiPhone run produced:

```text
uid=501 euid=501 gid=501
IOServiceOpen: 0
ASYNC selector 17: 0x00000000
5-second race: 67,885 open/close cycles
selector-17 calls: 102,321; ok=13,133; no panic
```

The run produced no controlled kernel pointer, arbitrary destination/value,
credential mutation, UID transition, or device crash.  It confirms reachability
of the vulnerable pre-fix lifecycle path, not a completed kread/kwrite.

## Verdict

**Confirmed kernel-side UAF candidate / 27.2 hardening delta.** The missing
primitive is still the post-free object-reuse or stale-node consumption step.
The current evidence does not justify claiming arbitrary kernel read/write.
