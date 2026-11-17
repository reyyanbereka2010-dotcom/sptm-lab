# `ipc_entry_alloc_name` bounds recheck — A15 / 24A446 → 24B119

## Verdict

**Kernel IPC table hardening; confidence: High for the function identity and
diff, Medium for exploitability.** The pair is the internal name-allocation
routine used by `mach_port_insert_right`. B119 adds a second table-extent
validation before dereferencing a nested IPC entry. The old code shows a
credible invalid-metadata/OOB-read condition, but the table count is
kernel-owned and no arbitrary write or KRW primitive is established.

## Function identity and pair

The A446 body matches the local XNU `ipc_entry_alloc_name(space, name,
entryp)` signature: it validates the user-supplied port name, derives its
index/generation, walks the authenticated IPC table, and returns an entry
through a kernel pointer supplied by its caller.

```text
A446  0xfffffff00a204664 .. 0xfffffff00a2048c8  (153 instructions)
B119  0xfffffff00a2445f4 .. 0xfffffff00a244894  (168 instructions)
```

The A446 code already rejects an index above the table maximum, invalid
generation bits, and index zero. It then uses the requested index to calculate
the outer 24-byte entry offset. In the existing-entry path it reads a nested
table count, multiplies it by the same 24-byte stride, and dereferences the
derived entry after only a pointer-wrap test and an equality check against the
requested index. If the internal count/size invariant is stale or inconsistent,
that derived load can leave the table allocation.

B119 adds an explicit `umull`/`add`/`cmp`/`b.hi` sequence for that nested count.
The invalid branch sets a null candidate and reaches a `brk #0xbffc` assertion
site rather than loading the unchecked entry. The later stores copy fields
between authenticated IPC entries and the caller's kernel output structure;
they do not use a user pointer as a destination.

## Reachability and privilege boundary

Static call-graph reachability is:

```text
Mach trap 21: _kernelrpc_mach_port_insert_right_trap
  0xfffffff00a223c04 → 0xfffffff00a21241c → 0xfffffff00a204664
```

The local XNU source confirms that trap 21 copies in a port right and calls
`mach_port_insert_right`, which then reaches `ipc_object_copyout_name` and
`ipc_entry_alloc_name`. A normal process can therefore invoke the surrounding
IPC code and choose the requested port name, but the nested table count, table
base, and entry metadata are still maintained by the kernel. The static
evidence does not show a way for the caller to set those values independently.

## Assessment and limits

- **Confirmed:** B119 adds a bounds check before the nested table load and
  retains authenticated table pointers and fixed kernel destinations.
- **Credible old-build class:** invalid internal table metadata could cause an
  out-of-bounds read or fail-stop if an invariant were violated.
- **Not demonstrated:** attacker control of the table invariant, a write
  outside an IPC entry, pointer disclosure, kread, kwrite, or uid transition.
- **Device decision:** no MiPhone port-name spray or malformed IPC campaign was
  run. Valid names exercise normal table management; invalid names stop at the
  existing checks and do not distinguish the patched branch. Crash pressure is
  not justified by this evidence.

`kread backend: NONE`; `kwrite backend: NONE`; `target proof: CLOSED`.
