# Small indirect-vtable groups recheck — A15 / 24A446

## Scope

This pass followed the smallest kernel `instance_vtable` groups in the Workstream-A inventory that had a copy-loop or pointer-store sink: vtable offsets `0x4b8`, `0x260`, and `0x208`. The target was to distinguish a real attacker-controlled kernel destination from ordinary IOKit output, object bookkeeping, logging, or a statically over-approximated indirect call.

## Static results

### `instance_vtable:0x4b8`

The callsite is `0xfffffff00aa1a040`, with targets `0xfffffff00a96de54` and `0xfffffff00aa13400` and a reported sink at `0xfffffff00aa1360c`.

The `0xfffffff00aa13400` target validates the two input words before entering its internal power-management list/lock path:

```text
lsr x9,x1,#0x20; cbnz x9,bad
cbz x2,bad
...
ldr/compare validated internal list entries
...
str x8,[sp]        ; diagnostic argument
...
str x9,[x2]        ; output/state slot after the internal path completes
```

The destination is an output/state argument to an internal IOPM operation; the value is a status/state result, not an attacker-selected kernel address or attacker-selected kernel value. The sibling target `0xfffffff00a96de54` dispatches through the global power-management object at a fixed vtable slot and has no user-controlled indexed store. The reported sink is a status/error helper and does not become an arbitrary write.

### `instance_vtable:0x260`

The target `0xfffffff00a945e20` is the `IOService+0x260` path. The reported sink `0xfffffff00a945e98` only calls the kernel logging/error helper with two values staged on the stack. The surrounding target performs provider/message checks and returns a Boolean. There is no copy length, user-controlled index, indirect destination, or kernel write primitive.

### `instance_vtable:0x208`

The AGX/IOGPU candidate reaches `0xfffffff00a92b48c`; its adjacent helper `0xfffffff00a92b580` receives an object/output slot and, only after an internal object lookup succeeds, stores the internal object pointer to that slot:

```text
mov x19,x2
...
cbz x19,skip_output
cbz w22,skip_output
...
str x20,[x19]
```

This is an ordinary kernel-to-caller output assignment. The destination is not selected as an arbitrary kernel address, and the stored value is not an arbitrary value. The live AGX handler audit already bounds the app-visible table; selector 8 is the only resource path reached by the crafted type-0x82 test, and its returned resource span equals the backing allocation.

## Device confirmation

The installed helper was queried on MiPhone (iPhone14,6 / iOS 27.0.1 / 24A446):

```text
probe AGXAcceleratorG14P 1
  type 1: open success

probe -methods AGXAcceleratorG14P 1
  selectors 0..7, 9..39: all-BadArgument
  selector 8: 96..1024-byte shapes -> 0xe00002be (NoResources)

f1test
  wrap accepted; non-wrapping control rejected
  current run did not report an expanded resource span

id
  uid=501 euid=501 gid=501

krwprep status
  target proof: CLOSED
  kread backend: NONE
  kwrite backend: NONE
```

The earlier full type-0x82 control run remains the stronger AGX evidence: normal and wrapped surfaces returned spans equal to their allocations (`0x4000` and `0x10000`), not the wrapped logical size.

## Verdict

All three small groups are **closed as kernel R/W primitives** on this build. The `0x4b8` and `0x260` rows are internal power-management/message/logging paths. The `0x208` row is an AGX object-output path, but its destination/value pair is not attacker-controlled and the only live resource route remains allocation-bounded. No kernel address change, arbitrary kernel value write, kernel pointer leak, crash, credential mutation, or uid-0 transition was observed.

