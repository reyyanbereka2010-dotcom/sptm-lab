<!--
[INPUT]: depends on the hash-pinned 24A446 and 24B156 kernelcaches;
        exact `LC_FUNCTION_STARTS` parser callers; and the A446/B156
        downstream parser and non-parent caller receipts.
[OUTPUT]: records the shared object-lookup helper checks that precede
          several AppleSEPKeyStore parser calls, including allocator,
          page-type, owner, and lifetime-boundary evidence.
[POS]: host-only provenance follow-up. It closes only the reviewed
       lookup-pointer validation question. It does not close parser
       table span, source capacity, ownership after return, or indirect
       dispatch, and it does not claim a kernel read/write primitive.
-->

# AppleSEPKeyStore parser object-lookup recheck — 2026-11-28

## 1. Core implementation

This is a host-only, read-only comparison of the pinned A446 and B156
kernelcaches. No MiPhone operation, parser-input construction, installation,
or firmware operation was performed.

The shared lookup helper is:

| Build | Helper | Normalized comparison |
|---|---:|---|
| 24A446 | `0xfffffff00a7ab1dc` | 110 instructions, span `0x1b8` |
| 24B156 | `0xfffffff00a7eecb0` | Same instruction skeleton |

The helper performs these checks before it returns an internal object:

1. It enters the object guard protocol at `object + 0x8`.
2. It rejects a null object and requires the state byte at `object + 0x71`.
3. It authenticates the pointer at `object + 0x78`.
4. It authenticates the nested pointer at `nested + 0x50`.
5. It checks the nested pointer against the kernel allocator bounds.
6. It checks the allocator page calculation and page type.
7. It checks the nested object's owner pointer against the input object.
8. It walks the linked entries and applies the supplied identifier filters.
9. It checks the supplied range against the entry interval.
10. It releases the object guard before returning the selected entry.

The A446 and B156 instruction skeletons are equal. The changed instructions
are the expected build-local global addresses and helper targets.

## 2. Parser-field boundary

The parser callers use the returned or existing object fields as follows:

```text
x0 = [object + 0x50]    parser source pointer
x1 = [object + 0x40]    parser byte-span
```

The lookup helper does not read or validate either field. It does not prove
that the source allocation has at least the forwarded span. It also does not
prove that the selected object remains owned for the complete downstream
parser call after the helper returns.

The four small wrappers and the two larger sibling paths preserve this same
field contract. The thin wrapper adds a check that an adjacent field is at
most `0x40`, but that check is not shown to be the capacity of the parser
source at `object + 0x50`.

The larger helper family separately calls the C00C validator with the same
source and span fields in its own path. That is useful for that path only.
The independent caller census already shows that the C00C validator does not
dominate every downstream parser call.

## 3. Bounded conclusions

| Question | Result |
|---|---|
| Does the shared lookup reject an invalid or unowned nested pointer at the reviewed boundary? | **Scoped clean negative.** It uses authenticated pointers, allocator/page checks, an owner check, and a guarded linked-entry walk. |
| Does the lookup prove the parser source capacity? | **No. OPEN.** It never validates the `+0x50` source against the `+0x40` span. |
| Does the lookup prove ownership through the parser call? | **No. OPEN.** The post-return ownership interval is not established by this body. |
| Does the lookup add a caller-selected kernel destination or value? | **No observed path.** The reviewed body only selects an internal entry. |
| Is the parser table-span gap closed? | **No. OPEN.** The parser still loads `base + 0xc + index * 8` before an independently proven table-span check. |
| Is arbitrary kernel read or write demonstrated? | **No.** |

## 4. Final disposition

> **Scoped clean negative for shared lookup-pointer validation.** The helper
> validates the internal object and nested entry at its own boundary in both
> builds. The AppleSEPKeyStore parser remains an **OPEN static lead** because
> source capacity, ownership after helper return, indirect dispatch, and the
> pre-load table-span contract remain unresolved.

Standing verdict:

```text
kread backend: NONE
kwrite backend: NONE
target proof: CLOSED
```

## 5. Verification

- A446 SHA-256: `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71`.
- B156 SHA-256: `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4`.
- Tool check: 21/66 known tools; 4/5 iOS tools present.
- Input verification: `sh ../lab/verify_inputs.sh` passed.
- Device state: MiPhone remained connected and untouched.
- No source, firmware, device, or trigger artifact was changed.

## 6. Taste self-check

- The allocator and owner checks are not generalized into a capacity proof.
- The guard protocol is not described as a persistent reference without a
  separate ownership proof.
- A missing table-span check is not promoted to a confirmed OOB or R/W bug.

