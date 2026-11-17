# Openable indexed-store provenance recheck — 2026-11-10

## Scope

This follows the corrected tail-call/atomic-store scan recorded in
`results/openable_idxstore_tool_fix_2026-11-10.md`. The corrected scan produced
497 reachable rows at 105 sites across the app-openable surface. This pass
followed the highest-risk small-base candidates to their callers and checked
whether the indexed base, index, value, or length can originate at the user
boundary.

This is static, non-destructive analysis. No malformed request, kernel
corruption, credential change, deliberate crash, or new MiPhone input was sent.

## Findings

### IOSurface `0xfffffff009c51ad4`: internal five-field record, not a user destination

The helper preserves its arguments as:

```text
x19 = x3   destination
x22 = x2   caller-supplied context/count argument
x20 = x0   internal record
```

It obtains an internal property object through `0xfffffff009c46970`, rejects a
property count of five or more (`cmp w0, #5; b.lo`), and obtains the record
byte count with `ldrb w23, [x20]`. The indexed write is:

```text
cmp  x0, #0xff
b.hi fail
strb w0, [x19, x22]
add  x22, x22, #1
ldrb w8, [x20]
cmp  x22, x8
b.lo loop
```

The only caller is `0xfffffff009c46b34`. It allocates/receives the internal
record in `x0`, saves it in `x20`, and passes the following destinations:

```text
0xfffffff009c46b58: x3 = x0 + 0x04
0xfffffff009c46b6c: x3 = x20 + 0x08
0xfffffff009c46b88: x3 = x20 + 0x0c
0xfffffff009c46ba4: x3 = x20 + 0x10
0xfffffff009c46bc0: x3 = x20 + 0x14
```

The final call is a tail branch at `0xfffffff009c46be4`, but it uses the same
`x3 = x20 + 0x14` setup. The record factory reaches the A446 allocator wrapper
at `0xfffffff009c6ff8c` with a 0x20-byte allocation. Thus the five four-byte
component fields occupy offsets `0x04..0x17` inside the allocation. The source
is an internal property array; no user pointer is copied into `x3`.

The helper’s value check also rejects values above one byte before the store.
Therefore this chain has no externally controlled destination, no unbounded
index, and no evidence of an out-of-bounds write or kernel R/W primitive.

### IOSurface `0xfffffff009c53058`: fixed component copy

The helper caps the input count to four (`cmp w2, #4` / `csel`) and derives the
destination bases from `x0 + 0x38` through `x0 + 0x48`. The loop copies five
parallel byte streams for at most four iterations. The resulting writes stay
within the fixed internal component record; the source is an internal array,
not a user-provided address.

### AppleJPEG, ANE, and remaining new rows

The 31 new AppleH11ANEInterface rows are constructor, clear, or object-local
state operations. The seven AppleJPEG rows resolve to fixed object offsets or
bounded conversion loops; no row has a user-derived base and index pair. This
matches the separate declared-buffer result: 36 openable tables and 298
selectors, with zero declared-buffer findings.

## Version comparison and device decision

The IOSurface helper chain is semantically unchanged in the 24B119 comparison:

```text
24A446                         24B119
0xfffffff009c51ad4             0xfffffff009c8dca4
0xfffffff009c53058             0xfffffff009c8f228
0xfffffff009c4d20c             0xfffffff009c893dc
0xfffffff009c3d874             0xfffffff009c79a44
0xfffffff009c46b34             0xfffffff009c82d04
```

No MiPhone test is justified for this candidate: static provenance closes the
only apparent arbitrary-destination path before an external input could add
meaningful evidence. Repeating the same factory call would only reproduce
object creation, not test kernel memory safety.

## Verdict

The corrected scanner closed a real coverage gap, but the expanded result did
not uncover a kernel read, kernel write, pointer disclosure, privilege change,
or attacker-controlled indexed store. The IOSurface path is an internally
bounded component-field initializer.

```text
target proof: CLOSED
kread backend: NONE
kwrite backend: NONE
```
