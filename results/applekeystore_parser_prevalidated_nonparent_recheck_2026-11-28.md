<!--
[INPUT]: hash-pinned 24A446 and 24B156 kernelcaches; the AppleSEPKeyStore
        downstream parser; the remaining direct caller census; and exact
        disassembly for one non-parent caller family.
[OUTPUT]: records the source/span validation and direct field-stability result
          for one parser caller family in both pinned builds.
[POS]: host-only follow-up to the AppleSEPKeyStore parser lead. It closes
       only the reviewed caller's direct source/span overwrite question and
       does not close the parser's other callers, table-span, capacity,
       ownership, lifetime, or indirect-dispatch contracts.
-->

# AppleSEPKeyStore pre-validated non-parent parser path — 2026-11-28

Date: 2026-11-28  
Scope: host-only static comparison of iOS 27.0.1 `24A446` and iOS 27.2.1
`24B156`. No MiPhone I/O, installation, recovery, firmware operation, or
trigger construction was performed.

## Build pins and path

| Build | Preparation call | Preparation helper | Transform helper | Parser call |
|---|---:|---:|---:|---:|
| 24A446 | `0xfffffff00a7a8c54` | `0xfffffff00a7a839c` | `0xfffffff00a7a96b4` | `0xfffffff00a7a990c` |
| 24B156 | `0xfffffff00a7ec728` | `0xfffffff00a7ebe70` | `0xfffffff00a7ed188` | `0xfffffff00a7ed3e0` |

The normalized path is the same in both images. The parent creates a local
record at `sp+0x40`, calls the preparation helper, and exits when the helper
returns a nonzero result. Only the success edge calls the transform helper.

## Source and span contract

The preparation helper first clears the local record. It then stores the
caller-supplied span at record offset `+0x40`, loads the source pointer from
the input object, and stores that pointer at record offset `+0x50`. It calls
the build-local format validator with those same source and span values. A
nonzero validator result returns through the failure path before the parent
can call the transform helper.

For the `C00C` format, the validator checks the encoded header length against
the supplied span and checks the decoded table count against
`(length - 0xc) >> 3` before its own table walk. The corresponding count-check
sites are `0xfffffff00a7a86a8` in A446 and `0xfffffff00a7ec17c` in B156.
Other format variants remain outside this scoped conclusion.

## Parser-call stability

At the parser call, the transform helper reloads the source and span from
`[record+0x50]` and `[record+0x40]`. The direct instruction interval between
the preparation return and the parser call contains no direct store to those
record offsets and no intervening call instruction. The A446 and B156
instruction shapes are relocation-equivalent.

This closes the direct source/span overwrite question for this caller family.
It does not prove that the downstream parser's indexed table load is safe for
every format. The parser still loads a table entry before an independent
table-span proof, and that proof is not established for all callers.

## Disposition

| Question | Result |
|---|---|
| Does preparation precede the reviewed parser call? | **Yes.** The success edge dominates the transform call. |
| Does the preparation helper validate the same source and span later used by the parser? | **Yes, for the reviewed direct field flow.** |
| Is there a direct overwrite of the source or span before the parser call? | **No.** |
| Does this close the complete AppleSEPKeyStore parser lead? | **No.** Other callers, indirect entries, table-span proof, capacity, ownership, and lifetime remain OPEN. |
| Is an OOB read, disclosure, arbitrary `kread`, or arbitrary `kwrite` demonstrated? | **No.** |

**Verdict: scoped clean negative for direct source/span stability on this
pre-validated non-parent path.** Preserve the broader AppleSEPKeyStore parser
item as **OPEN**.

## Verification

- Exact ARM64 disassembly: repository `lab/kc/dis_va.py`.
- Pinned input verification: `sh ../lab/verify_inputs.sh` passed.
- iOS tooling check: 21/66 known tools present and 4/5 iOS tools present.
- MiPhone remained untouched.

