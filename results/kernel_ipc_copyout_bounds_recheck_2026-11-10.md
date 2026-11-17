# Kernel IPC table bounds recheck — A15 / 24A446 → 24B119

## Verdict

**Security hardening / invalid-state fail-stop; confidence: High for the code
change, Medium for exploitability.** The matched function adds an
overflow-safe `count * 0x18 + 0x18` check before dereferencing an internal
variable-length IPC table entry. The old body could turn a failed range check
into a null/invalid dereference. B119 routes the invalid state to an explicit
trap/assert path rather than performing that load; it does not establish that
the resulting denial of service is eliminated. The diff does **not**
demonstrate an attacker-controlled out-of-bounds read/write, an information
disclosure, or a kernel read/write primitive.

## Exact pair and old condition

The exact A446→B119 pair is:

```text
A446 0xfffffff00a203b20 .. 0xfffffff00a203c5c  (79 instructions)
B119 0xfffffff00a243b60 .. 0xfffffff00a243cb0  (84 instructions)
```

A446 authenticates an object-associated pointer, reads a 32-bit count from
`[base + 0xc]`, and derives an element address using a 24-byte stride. It
computes the required extent with a 32-bit multiply/shift sequence and then
selects either the derived address or zero when the extent exceeds the
metadata bound. The next instruction is nevertheless:

```text
ldr w9, [x23, #0xc]
```

Thus an invalid extent can produce a null/invalid load. The arithmetic and
pointer-wrap checks also leave an integer-overflow/invalid-metadata condition
in the old path; the disassembly alone does not prove that an attacker can
set the table count or bound independently.

## B119 change

B119 makes the length calculation explicit:

```text
ldr  w22, [x8, #0xc]!
mov  w11, #0x18
umull x11, w22, w11
add  x11, x11, #0x18
cmp  x11, x9
b.hi invalid
...
cbz  x23, invalid_assert
ldr  w9, [x23, #0xc]
```

The invalid path ends at a `brk #0xbffc` assertion site in the B119 body, so it
exits before the table-entry load but can still panic the kernel if the bad
state is reached. The later stores are
still to object/table fields derived from the authenticated IPC structures;
they are not user-selected destinations. The apparent `[x8 + 0xc]` to `[x8]`
store difference follows from B119's pre-indexed load moving `x8` to the
count field; it is not a new arbitrary write.

## Reachability and boundary

The static call graph reaches the A446 function through:

```text
Mach trap 13: task_dyld_process_info_notify_get_trap
  0xfffffff00a22486c → 0xfffffff00a2120f0 → 0xfffffff00a203b20
```

The local XNU source identifies trap 13 as returning the current task's DYLD
notifier port names. It performs bounded `mach_copyin`/`mach_copyout`, locks
the task IPC state, and uses `ipc_port_copyout_send` for the returned rights.
The candidate therefore sits on a real kernel IPC capability-management path,
but its count, table base, and entry metadata are kernel-owned. A normal
sandboxed caller can reach the public trap entry point only to the extent that
its current task has the required notifier state; the evidence does not show
that a sandbox can manufacture the malformed table invariant that the old
branch mishandles.

## Impact assessment

- **Confirmed:** B119 rejects an invalid/overflowing internal table extent
  before the old invalid load and fail-stops at an assertion; the change is
  present in the A15 kernel image.
- **Plausible:** A446 could be crashed by reaching the bad state, and B119 can
  still fail-stop if the invariant is violated. This remains a kernel
  denial-of-service candidate if the state can be induced.
- **Unconfirmed:** attacker control of the count/bound, an actual A446 crash,
  an OOB access beyond the table, pointer disclosure, kernel read, kernel
  write, credential modification, or uid-0 transition.
- **Device test:** no malformed IPC state or crash pressure was sent to MiPhone.
  A benign trap call would not distinguish this branch, while a useful trigger
  would deliberately target an invalid kernel invariant. Static evidence is
  sufficient to classify the patch and does not justify a destructive device
  test.

## Next inspection targets

1. The A446/B119 implementation pair corresponding to `0xa2120f0`, especially
   its selector dispatch and the caller at `0xa224b3c`.
2. `ipc_object_copyout`, `ipc_port_copyout_send`, `ipc_entry_claim`, and
   `ipc_entry_grow_table` in the matching kernel source/KDK.
3. The `ipc_entry_table` layout and its count/size invariants, including the
   24-byte element stride and the authenticated table-pointer encoding.
4. The `task_dyld_process_info_notify_get_trap` copy-in/copy-out path and the
   policy-controlled register/deregister operations that can populate the
   notifier array.

**KRW status:** no kread or kwrite primitive was found. `kread backend: NONE`;
`kwrite backend: NONE`; `target proof: CLOSED`.
