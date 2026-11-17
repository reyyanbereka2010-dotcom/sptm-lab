# Core guard-to-indexed-store revalidation — 24A446 → 24B119

## Scope

The full guard-to-indexed-store scan was rerun over the core-kernel delta after
the AppleAVD and IOHID follow-ups.  The scan is a candidate generator; a
register-indexed store is not a kernel write primitive unless both its
destination and value can be driven by the app.  This pass used exact A446 and
B119 disassembly around the three core-kernel candidates and did not perform
memory corruption or crash testing.

## Exact store review

| Pair | Store in B119 | Provenance of destination/index/value | Assessment |
|---|---|---|---|
| `0xfffffff00a7a4984` → `0xfffffff00a7e8424` | fixed-field store in the paired function | the offset is selected from a byte-tagged enum and the base is a current kernel object; the added code is NULL/PAC/list-link hardening | fixed bookkeeping, not an attacker-indexed store |
| `0xfffffff00a3660c0` → `0xfffffff00a3a6c94` | `str x8,[x9,x10,lsl#3]` at `0xfffffff00a3a7144` | `x9` comes from an internal bitmap/table pointer at `object+0x88`; `x10` is extracted from the internal object field at `object+0x20`; the value clears a bit selected by the same object field | internal bitmap clear |
| `0xfffffff00a33f0c8` → `0xfffffff00a37fd68` | `str x11,[x10,x9,lsl#3]` at `0xfffffff00a381300` | `x10` is the internal bitmap base; `x9` is a packed field-derived bitmap index; the value sets a bit derived from another packed field. The later range checks validate the object/page interval, not a user pointer | internal bitmap update |

For the second pair, the A446 and B119 sequences are structurally the same:
extract a bit position and a table index from an internal object, test the
bitmap bit, then clear it with a read-modify-write.  B119 moves the code with
the surrounding function rewrite; it does not turn the table base into a user
pointer or add a user-controlled value.

For the third pair, the indexed store is likewise part of object/page-state
bookkeeping.  The function receives several kernel objects, but the store
base is loaded from an object-owned bitmap pointer and the index is a packed
field of that object.  No `copyin`, `copyout`, external-method argument, or
user address reaches the store in the inspected slice.

## Reachability and device decision

The candidate functions also occur in the existing ioctl/sysctl/MIG shape
inventories, but those references are graph/heuristic observations, not proof
that the indexed store is a public handler with user-controlled object state.
The existing syscall, ioctl, sysctl, and MIG audits already classify these
bitmap/field updates as kernel-internal.  MiPhone is connected, but there is
no specific benign input that would add evidence to this closed dataflow; a
new selector sweep or crash-pressure run would only repeat closed coverage.

## Verdict

The revalidation finds no new memory-safety sink and no kernel read/write
primitive.  The only remaining kernel-related items are the separately tracked
decmpfs disclosure and IOSurface selector-17 lifecycle hypothesis; neither
provides a verified arbitrary kernel destination or value.

```text
new app-controlled kernel destination: none
kread backend: NONE
kwrite backend: NONE
uid-0: not observed
```
