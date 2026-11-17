# Kernel IPC table-walk guard recheck — A15 / 24A446 → 24B119

## Verdict

**IPC table/free-list hardening with an invalid-state fail-stop; confidence:
High for the code change, High that it is not a KRW primitive, and Medium for
exploitability.** The matched helper follows an authenticated IPC-table
pointer and reads `ie_next`-like metadata from 24-byte entries. A446 does not
explicitly validate the next-entry extent before continuing the walk. B119
adds an overflow-safe `count * 0x18 + 0x18` check and routes invalid metadata
to a `brk #0xbffc` assertion path. The helper contains no memory stores and
returns only a status, so it does not provide kread or kwrite.

## Exact pair and changed condition

```text
A446  0xfffffff00a203a58 .. 0xfffffff00a203b20  (50 instructions)
B119  0xfffffff00a243a68 .. 0xfffffff00a243b60  (62 instructions)
```

Both versions authenticate the object-associated table pointer at `x0 +
0x48`, derive a table base/bound, and use a 24-byte entry stride. The A446
loop reads a 32-bit field at `[entry + 0xc]`, treats it as the next entry
index, computes `entry + index * 0x18`, and only performs a pointer-wrap
check before continuing. There is no explicit check that the computed entry
extent remains within the table allocation before the next iteration's load.

B119 inserts:

```text
mov   w10, #0x18
umull x12, w11, w10
add   x12, x12, #0x18
cmp   x12, x8
b.hi  invalid
```

It then checks the derived pointer and sends invalid metadata to a
`brk #0xbffc` assertion site. This prevents the old unchecked walk from
continuing with an invalid derived entry, but it is a fail-stop, not a
recoverable error return.

## Reachability and privilege boundary

The call graph reaches this helper through the ordinary Mach path:

```text
Mach trap 13: task_dyld_process_info_notify_get_trap
  0xfffffff00a22486c → 0xfffffff00a2120f0 → 0xfffffff00a203a58
```

The local XNU source identifies trap 13 as a DYLD-notifier IPC query. The
surrounding path uses bounded user copy-in/copy-out and current-task IPC
state. A sandboxed process can reach the public trap only when its normal
notifier state permits the operation, but the table base, entry count, and
`ie_next` values consumed by this helper are kernel-owned. The disassembly
does not show a user-controlled index becoming an arbitrary table address.

## Primitive assessment

- **Confirmed:** B119 adds an explicit extent check before following the
  kernel-owned next-entry index.
- **Plausible old-build issue:** stale or corrupt IPC-table metadata could
  make A446 continue with an invalid entry pointer, potentially causing a
  kernel fault.
- **Not demonstrated:** attacker control of the table invariant, an actual
  A446 crash, an out-of-bounds read beyond a live allocation, pointer
  disclosure, arbitrary read, arbitrary write, credential modification, or
  uid transition.
- **KRW relevance:** the helper has no stores, does not copy data to userland,
  and returns only a small status. It is not a kread or kwrite backend.
- **MiPhone:** no malformed IPC state, port spray, crash pressure, or
  deliberate invalid-state trigger was sent. A benign trap invocation would
  not distinguish this branch. The attached device was only rechecked
  read-only as iPhone14,6 / A15 / iOS 27.0.1 / 24A446.

## Next inspection targets

1. The complete A446/B119 bodies of `0xfffffff00a2120f0` and its trap-13
   caller, including the notifier registration and deregistration paths.
2. The generated `ipc_entry_table` accessors and the matching
   `ipc_space`/free-list invariants in the A15 kernel source or KDK.
3. `ipc_entry_grow_table`, table retirement, and concurrent notifier-table
   updates to determine whether any reachable race can invalidate the
   authenticated table metadata.
4. The exact user-copyout structure for trap 13, checking that no internal
   table field is serialized into the user buffer as a pointer.

**KRW status:** no kread or kwrite primitive was found. `kread backend: NONE`;
`kwrite backend: NONE`; `target proof: CLOSED`.
