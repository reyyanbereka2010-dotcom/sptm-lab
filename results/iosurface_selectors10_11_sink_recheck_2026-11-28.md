<!--
[INPUT]: depends on the hash-pinned 24A446 and 24B156 kernelcaches;
        the IOSurface OOL selector sweep; and the A446/B156
        IOSurface handler and parser addresses.
[OUTPUT]: records the normalized selector-10 and selector-11 parser
          bodies, their direct store destinations, and the mapped-input
          write-back boundary.
[POS]: host-only sink review. It closes only the direct mapped-input
       write-back and caller-selected-destination questions for these
       two selectors. It does not close indirect object contracts or
       the broader COW impact question.
-->

# IOSurface selectors 10 and 11 sink recheck — 2026-11-28

## 1. Core implementation

This is a host-only, read-only comparison of the pinned A446 and B156
kernelcaches. No MiPhone operation, input construction, installation, or
firmware operation was performed.

The reviewed handlers map the external-method OOL descriptor through the
authenticated IOSurface memory-descriptor path. The existing selector sweep
shows the mapping is read-only in the kernel task. The mapped address and
length then enter selector-specific parser bodies.

| Selector | Build | Handler | Parser | Parser skeleton |
|---:|---|---:|---:|---|
| 10 | 24A446 | `0xfffffff009c5f59c` | `0xfffffff009c62e90` | equal to B156 |
| 10 | 24B156 | `0xfffffff009c9b784` | `0xfffffff009c9f078` | equal to A446 |
| 11 | 24A446 | `0xfffffff009c5f7ac` | `0xfffffff009c63318` | equal to B156 |
| 11 | 24B156 | `0xfffffff009c9b994` | `0xfffffff009c9f500` | equal to A446 |

The normalized A/B parser comparisons found equal instruction skeletons.
Only build-local helper addresses and data references differ.

## 2. Selector 10

The parser receives the mapped input through its input register and reads its
headers and fields. The direct stores in the parser body are limited to:

- a stack-local temporary at `[sp + 8]`; and
- the result-length slot at `[x23]`.

The direct output-copy call uses an `x24`-derived output record as its
destination. Its source is an internal object/result pointer and its length
comes from the parser's local result state. The body does not form a store
whose base is the mapped input pointer.

The parser also performs authenticated indirect object calls. Their complete
source, destination, and lifetime contracts are not resolved by this receipt.

## 3. Selector 11

The selector-11 parser reads the mapped input and passes the parsed state to
internal helpers. Its direct body has only the normal stack-save stores before
return. It has no direct store to the mapped input and no direct
caller-selected kernel destination.

The parser uses authenticated indirect object methods. Those methods remain
outside this direct-sink review.

## 4. Bounded conclusions

| Question | Selector 10 | Selector 11 |
|---|---|---|
| Direct store into the mapped OOL input | **CLEAN NEGATIVE** | **CLEAN NEGATIVE** |
| Direct caller-selected kernel destination | **CLEAN NEGATIVE** | **CLEAN NEGATIVE** |
| Direct kernel disclosure sink | **Not observed** | **Not observed** |
| Indirect object/provider contract | **OPEN** | **OPEN** |
| Broader CVE-2026-112576 COW integrity question | **OPEN** | **OPEN** |
| Arbitrary kernel read or write | **Not demonstrated** | **Not demonstrated** |

## 5. Final disposition

> **Scoped clean negative for the direct sink boundary.** Selectors 10 and
> 11 parse app-reachable OOL data in kernel context, but the reviewed bodies
> do not write back into the mapped input or select an arbitrary kernel
> destination. Indirect object calls and the broader COW state-transition
> question remain open.

Standing verdict:

```text
kread backend: NONE
kwrite backend: NONE
target proof: CLOSED
```

## 6. Verification

- A446 SHA-256: `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71`.
- B156 SHA-256: `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4`.
- Tool check: 21/66 known tools; 4/5 iOS tools present.
- Input verification: `sh ../lab/verify_inputs.sh` passed.
- Device state: MiPhone remained connected and untouched.
- No source, firmware, device, or trigger artifact was changed.

## 7. Taste self-check

- A parser read is not treated as a disclosure without an observation path.
- An indirect call is not treated as a write primitive without its destination
  contract.
- A direct sink negative is not generalized to the whole COW family.

