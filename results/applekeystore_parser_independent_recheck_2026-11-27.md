<!--
[INPUT]: hash-pinned 24A446 and 24B156 kernelcaches, the AppleSEPKeyStore
        descriptor and record-provenance receipts, and an independent parser
        caller census.
[OUTPUT]: independent disposition of the downstream table-span lead and its
          descriptor, capacity, lifetime, and caller-control boundaries.
[POS]: host-only confirmation record. It preserves the parser lead as open
       until the complete source and capacity contract is proven.
-->

# AppleSEPKeyStore parser independent recheck — 2026-11-27

Date: 2026-11-27  
Scope: host-only static analysis of iOS 27.0.1 `24A446` and iOS 27.2.1
`24B156`. No MiPhone I/O, installation, recovery, firmware operation, or
trigger construction was performed.

## Build pins

| Build | Parser | SHA-256 |
|---|---:|---|
| 24A446 | `0xfffffff00a7a5fcc` | `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71` |
| 24B156 | `0xfffffff00a7e9a98` | `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4` |

## Parser ordering

Both parsers perform this sequence:

```text
read count from [base + 8]
compute table base as base + 0xc
compute table entry as base + 0xc + index * 8
load the table entry
check the encoded record offset
check record-header and record-end bounds
```

The A446 table-entry address is formed at `0xfffffff00a7a602c` and loaded at
`0xfffffff00a7a6040`. The B156 equivalents are
`0xfffffff00a7e9af8` and `0xfffffff00a7e9b0c`.

Neither build proves `count * 8 + 0xc <= length` before the indexed table
load. The later checks protect the encoded record and its end, but they do not
retroactively protect the table-entry load.

## Upstream contract

The independent review found no direct AppleSEPKeyStore helper call to the
parser or to the matching `0x8000` constructors. The fixed `0x1000` map
argument remains an instruction immediate. The mapping implementation uses
the descriptor's own length and offset zero, so the fixed-constant theory is a
clean negative.

The mapped source and length still pass through indirect `+0x78` and `+0x88`
operations. The indirect blob/factory stage is not fully resolved. Descriptor
ownership, object lifetime, backing capacity, and upstream template influence
remain unproven.

The exhaustive census found 14 direct parser callers in each build. Seven
load the source and length from internal record fields. Seven use stack-held or
computed values. None directly loads the parser source or destination from the
AppleSEP descriptor. This does not prove that an earlier object or template
cannot reflect external data.

## Caller-bound recheck

The corrected whole-fileset branch scan reproduced 14 direct calls to the
parser in each build. The calls are in `com.apple.kernel`, not in the
AppleSEPKeyStore kext section. The A446 callsites are:

```text
0xfffffff00a70c800  0xfffffff00a70cc94  0xfffffff00a70d6f8
0xfffffff00a70db9c  0xfffffff00a733fe0  0xfffffff00a73566c
0xfffffff00a7a8f34  0xfffffff00a7a8f7c  0xfffffff00a7a8fbc
0xfffffff00a7a8ffc  0xfffffff00a7a903c  0xfffffff00a7a907c
0xfffffff00a7a990c  0xfffffff00a7aae0c
```

The B156 scan found the corresponding 14-call family at:

```text
0xfffffff00a74fe38  0xfffffff00a7502cc  0xfffffff00a750c8c
0xfffffff00a751130  0xfffffff00a777518  0xfffffff00a778bcc
0xfffffff00a7eca08  0xfffffff00a7eca50  0xfffffff00a7eca90
0xfffffff00a7ecad0  0xfffffff00a7ecb10  0xfffffff00a7ecb50
0xfffffff00a7ed3e0  0xfffffff00a7ee8e0
```

Both builds also contain a related outer `C00C` validator. It checks the
input length against the record-header length and checks the decoded count
against `(length - 0xc) >> 3` before that validator's own table walk:

| Build | Validator | Count check |
|---|---:|---|
| 24A446 | `0xfffffff00a7a861c` | `cmp w23, (length - 0xc) >> 3` at `0xfffffff00a7a86a8` |
| 24B156 | `0xfffffff00a7ec0f0` | `cmp w23, (length - 0xc) >> 3` at `0xfffffff00a7ec17c` |

This is useful evidence for one upstream format path. It is not a closure of
the downstream parser lead. The validator is a separate helper, and the
current disassembly does not prove that its check executes on every path to
`0xfffffff00a7a5fcc` or `0xfffffff00a7e9a98`. The multi-stage caller at
A446 `0xfffffff00a7a8bc4` and its B156 counterpart receives source/length
inputs through internal parsing helpers, then supplies the downstream parser
with either record fields or stack-held values. No direct descriptor-to-parser
dataflow or complete lifetime/capacity contract was found.

| Question | Scoped result |
|---|---|
| Does a related upstream validator prove a count bound on its own input? | **Yes, in both builds.** |
| Does that validator dominate every downstream parser call? | **Not proven.** |
| Are the immediate parser call inputs directly loaded from the AppleSEP OOL descriptor? | **No direct load observed.** |
| Is the downstream table-span issue closed? | **No. It remains OPEN.** |

This follow-up narrows the lead to an unresolved control-flow and
source-capacity contract. It does not establish an OOB read, disclosure,
arbitrary kernel read, or arbitrary kernel write.

## Bounded conclusions

| Question | Verdict |
|---|---|
| Is the pre-load table-span proof missing? | **Yes, in both builds.** |
| Is the missing proof alone a confirmed OOB read? | **No.** The complete source, capacity, lifetime, and observation path are unresolved. |
| Is the fixed `0x1000` descriptor-length theory confirmed? | **No. Clean negative for that theory.** |
| Is there a direct descriptor-to-parser or descriptor-to-constructor path? | **No direct path observed at the reviewed boundaries.** |
| Is there a confirmed stable kernel disclosure? | **No.** |
| Is arbitrary kernel read/write demonstrated? | **No. Clean negative for the inspected sinks.** |
| Is the complete AppleSEP parser path clean? | **No. It remains unresolved.** |

## Final disposition

> **UNRESOLVED static parser-bound lead.** Both pinned images load the indexed
> table entry before proving the table span. No confirmed OOB, disclosure,
> arbitrary kernel read, or arbitrary kernel write is established.

This receipt independently confirms the existing open status. It does not
close the upstream descriptor/factory contract and does not justify a device
test.

## Verification

- iOS tooling check: 21/66 known tools present and 4/5 iOS tools present.
- `class-dump` is absent; `plutil`, `codesign`, `otool`, and `lipo` are present.
- `sh ../lab/verify_inputs.sh` passed for the pinned inputs.
- No files were changed by the independent review.

