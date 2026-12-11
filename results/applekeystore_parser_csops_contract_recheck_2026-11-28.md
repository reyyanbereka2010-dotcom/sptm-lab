<!--
[INPUT]: hash-pinned 24A446 and 24B156 kernelcaches; the A446 csops body;
        the A446/B156 AppleSEPKeyStore parser wrappers; and the existing
        shared-object lookup and parser-boundary receipts.
[OUTPUT]: records the direct user-argument to parser-source dataflow for the
          csops-related path and separates that scoped negative from the
          unresolved parser capacity, lifetime, and indirect-dispatch paths.
[POS]: host-only AppleSEPKeyStore parser contract follow-up. It does not
       claim an app-reachable OOB, disclosure, arbitrary kread, or kwrite.
-->

# AppleSEPKeyStore parser `csops` contract recheck — 2026-11-28

## 1. Core implementation

This is a host-only, read-only comparison of the pinned A446 and B156
kernelcaches. It did not contact MiPhone, invoke `csops`, construct a parser
input, or build an exploit.

| Build | Kernel | SHA-256 | Parser |
|---|---|---|---|
| 24A446 / iOS 27.0.1 | `kernel-24A446.decompressed` | `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71` | `0xfffffff00a7a5fcc` |
| 24B156 / iOS 27.2.1 | `kernel-24B156.decompressed` | `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4` | `0xfffffff00a7e9a98` |

### A446 direct argument flow

The A446 `csops` syscall entry is `0xfffffff00a74b76c` and its shared body
starts at `0xfffffff00a74b788`. The first scalar argument is carried through
the process lookup path. The body reaches `0xfffffff00a744f94` with that
scalar, then keeps the returned process object in an internal register. The
user output pointers remain separate registers.

Two body branches call the process-associated lookup wrapper at
`0xfffffff00a70c714`:

| Callsite | Input to wrapper | Wrapper result | Source control observed |
|---|---|---|---|
| `0xfffffff00a74be14` | kernel process object | authenticated object or null | no user pointer passed as the source |
| `0xfffffff00a74bed8` | kernel process object | authenticated object or null | no user pointer passed as the source |

The wrapper authenticates the process object's `+0x538` field, passes the
result to the shared lookup helper `0xfffffff00a7ab1dc`, and forwards the
process object's `+0x540` selector metadata. It does not load a source
address from the user argument area.

The `csops` body also calls `0xfffffff00a7a62fc` at
`0xfffffff00a74be44`. That helper clears two stack output slots, checks the
internal object metadata, obtains an internal record from the object's
`+0xc8` field, and forwards the byte-swapped 32-bit field at record `+4` as a
length-related value. The outputs are written to the caller's stack slots.
The later `0xfffffff00a74c580` call receives those outputs together with the
user destination and user length. The user values are therefore used on the
output side after the internal source has been selected.

### Parser wrapper boundary

The A446 parser-bearing accessor at `0xfffffff00a70c7c8` first tests the
object flag at `+0x20`. On the accepted branch it loads:

```text
source = object[+0x50]
span   = object[+0x40]
```

It passes those fields to `0xfffffff00a7a5fcc`. The source and span are both
loaded from the returned internal object. The accessor has no direct load of
a user pointer or user-supplied kernel address.

The A446 direct branch census found zero direct `BL` or `B` references to the
accessor entry and zero exact aligned data pointers to the entry in the
scanned image. This does not exclude PAC-bearing or computed dispatch.

### B156 comparison

The B156 parser accessor has the same normalized shape at
`0xfffffff00a74fe00`, with the parser call at `0xfffffff00a74fe38`:

```text
source = object[+0x50]
span   = object[+0x40]
```

The B156 shared parser is `0xfffffff00a7e9a98`. The B156 `csops` body begins
at `0xfffffff00a78ed88` and contains additional lookup and validation code.
The old A446 wrapper entry has no direct B156 `BL` reference in the bounded
branch scan. The direct parser census and prior indirect-dispatch receipts
therefore remain the authoritative reachability boundary; this recheck does
not infer a missing B156 entry from address similarity.

## 2. Taste self-check

### Scoped clean negative

For the reviewed `csops` path, the direct user-to-parser source relation is
not present. The user-controlled scalar selects a process lookup. The parser
source and span come from fields of an authenticated, kernel-owned object.
The user pointers appear as output destinations after the internal source
selection. This closes only the question of a direct caller-selected kernel
address or direct caller-selected kernel destination at these callsites.

### Still open

This result does not prove any of the following:

- the `+0x50` source allocation is large enough for the `+0x40` span;
- the returned object and source record stay live through the parser;
- all indirect callbacks preserve the same source and span contract;
- PAC-bearing, computed, or virtual dispatch cannot enter the accessor;
- the parser's pre-load table span is sufficient for every index;
- an independent parser caller cannot provide an app-influenced internal blob.

The standing kernel primitive status remains:

```text
kread backend: NONE
kwrite backend: NONE
target proof: CLOSED
```

No arbitrary kernel read or write, controlled kernel disclosure, or memory
corruption was demonstrated by this recheck.

## 3. Suggestions for improvement

Keep the accessor and the alternate B156 `csops` lookup path on the later
investigation list. Resolve the callback bodies and object lifetime before
reclassifying the broader parser lead. Do not use device testing for this
receipt alone because the missing evidence is a host-side source/capacity
contract, not a runtime trigger.

