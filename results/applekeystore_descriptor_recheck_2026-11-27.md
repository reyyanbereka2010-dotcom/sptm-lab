# AppleSEPKeyStore out-of-line descriptor recheck — 24A446 versus 24B156

<!--
[INPUT]: hash-pinned 24A446 and 24B156 kernelcaches, the AppleSEPKeyStore
        generic blob helper, the descriptor-slot map, and the resolved OSData
        factory/capacity sequence.
[OUTPUT]: records the fixed-constant negative and the unresolved descriptor
          source/length contract without converting it into a kernel R/W claim.
[POS]: host-only residual record for the AppleSEPKeyStore blob-selector audit.
      It separates constant formation, indirect descriptor operations, and the
      first internal destination check.
-->

Date: 2026-11-27  
Target: iPhone14,6, iOS 27.0.1 build `24A446`  
Comparison: iOS 27.2.1 build `24B156`  
Mode: host-only static review; no MiPhone I/O

## 1. Pinned artifacts

| Build | Artifact | SHA-256 |
|---|---|---|
| 24A446 | `lab/kc/kernel-24A446.decompressed` | `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71` |
| 24B156 | `.analysis/27.2.1_24B156/kernel-24B156.decompressed` | `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4` |

## 2. Descriptor load and fixed-length formation

The generic blob helper loads `IOExternalMethodArguments::structureInputDescriptor`
from `args + 0x40`. The A446 helper is `0xfffffff00915c5a8`; the B156
relocation is `0xfffffff009195798`.

Both builds contain the same relevant sequence:

```text
ldr      x0, [x0, #0x40]
cbz      x0, <inline-path>
ldr      x8, [descriptor-vtable, #0xe8]!
mov      w1, #0x1000
blraa    x8, x16
```

The descriptor slot `+0xe8` is the mapping slot in the local
`desc_read_scan.py` slot map. The concrete virtual implementation for this
descriptor object is not resolved by this receipt.

### Narrow clean negative

The `0x1000` argument is formed by an instruction immediate in both builds.
It is not loaded from `structureInputSize`, `structureInput`, or a caller-
controlled structure field. This closes only the question of caller control
over that particular argument.

## 3. Post-map source and length flow

After the authenticated mapping call returns, both builds use the returned
object through two further indirect operations:

```text
descriptor-map-result
    + vtable +0x78 -> x20
    + vtable +0x88 -> x1
    x20 -> x0
    x0/x1 -> OSData factory
```

The A446 calls are at `0xfffffff00915c608` and
`0xfffffff00915c62c`. The B156 equivalents are at
`0xfffffff0091957f8` and `0xfffffff00919581c`.

The direct factory stubs resolve to the common OSData creation path:

| Build | Local stub | Resolved factory |
|---|---:|---:|
| 24A446 | `0xfffffff00919cb1c` | `0xfffffff00a8be478` |
| 24B156 | `0xfffffff0091d5eac` | `0xfffffff00a902264` |

The factory forwards the source and length into the newly created object's
initialization operation. The source and length reaching this point therefore
come from indirect descriptor operations, not directly from the fixed
`0x1000` immediate.

## 4. First resolved destination sequence

The first resolved OSData consumer performs the following checks in both
builds:

1. Reject a null source.
2. Reject a zero length.
3. Call the new object's virtual `+0x78` operation with the requested length.
4. Load the destination candidate from the object field at `self + 0x18`.
5. Pass the internal destination, descriptor-derived source, and length to a
   direct copy helper.
6. Record the copied length at `self + 0xc`.

The destination field is internal to the newly created object. This is useful
provenance evidence, but it does not prove the capacity contract of the
descriptor-derived source and length because the incoming descriptor's
`+0xe8`, `+0x78`, and `+0x88` implementations remain indirect.

## 4.1 Resolved descriptor implementation and selector-fragment comparison

The descriptor `+0xe8` implementation is now resolved on both pinned builds.
On 24A446, the `IOMemoryDescriptor` vtable slot resolves to
`0xfffffff00a991724`. The corresponding 24B156 body spans
`0xfffffff00a9d5818` through `0xfffffff00a9d5884` and has an exact
27-instruction mnemonic match to the A implementation.

The implementation obtains the descriptor length through its `+0xb0` method,
uses offset zero for the mapping, passes that descriptor-derived length to the
mapping constructor, and ORs the caller options with `1`. This proves the
mapping implementation is not an unchecked copy of the AppleSEPKeyStore
caller's fixed `0x1000` value. It does not prove that the descriptor length is
safe for every descriptor object or that the resulting mapped range remains
live for every downstream consumer.

The three previously open AppleSEPKeyStore selector fragments were also
compared by reconstructing their 169-entry dispatch tables on both builds.
Selectors 101, 162, and 168 have identical normalized instruction sequences:

| Selector | A/B fragment instruction count | A/B normalized sequence |
|---:|---:|---|
| 101 | 1067 / 1067 | identical |
| 162 | 902 / 902 | identical |
| 168 | 1581 / 1581 | identical |

The normalization removes only build-specific branch and call addresses. It
does not remove field offsets, register use, indirect-call instructions, or
condition codes. These selectors therefore add no 24A446-to-24B156 fix delta.
The remaining OPEN status includes descriptor ownership, lifetime, capacity,
caller influence over the descriptor object, and the downstream parser's
descriptor-table span. No address-select backend or arbitrary kernel
read/write was found.

## 4.2 Downstream parser table-span residual

The downstream parser is present at `0xfffffff00a7a5fcc` on 24A446 and
`0xfffffff00a7e9a98` on 24B156. The normalized instruction sequences match
across the pinned builds.

The parser reads a nonzero descriptor count from `[base + 8]`, sets the table
base to `base + 0xc`, and loads each descriptor entry from
`base + 0xc + index * 8`. The parser then checks the entry's encoded record
offset against `length - 8`, checks the record header, and checks the record
end against `base + length`.

The reviewed loop has no preceding comparison that proves
`base + 0xc + index * 8` remains inside the supplied `[base, base + length)`
range before the table-entry load. The existing checks therefore prove the
encoded record range only after the table entry has been read. This is an
**OPEN static parser-bound lead** in both builds.

The direct callers load the parser source from record field `+0x50` and the
length from record field `+0x40`. The current evidence does not prove that
those fields are caller-controlled, that every returned record uses the
located `0x8000`-byte constructor, or that the source capacity covers the
forwarded length. The lead is not promoted to a confirmed app-reachable OOB
read, disclosure, or arbitrary kernel read/write. No write or direct copyout
to a caller-selected destination occurs in the parser body.

The whole-image branch scan found 14 direct parser callsites in each pinned
build. Seven callsites per build load the `+0x50` source and `+0x40` length
immediately before the parser call. The remaining seven callsites use stack-
held or computed inputs. This expands the static reachability set but does not
change the provenance result: the parser count remains sourced from an
unresolved buffer, and no caller-selected destination reaches the parser.

The complete matching `0x8000` constructor census adds a useful boundary. The
whole `com.apple.kernel.__text` scan found 72 `mov w1, #0x8000` occurrences per
build, but only two functions per build matched the full record-copy shape. In
all four functions, the parser-facing `+0x50` and `+0x40..+0x4f` values are
copied from an internal record/template register at the constructor boundary;
the final `+0x40` scalar is synthesized from the new object, and the `0x8000`
size is an immediate. The direct callers use internal object/list state or
stack-built templates. No direct dataflow from the AppleSEPKeyStore descriptor
helper into these constructors or their parser-facing fields was found. This
narrows, but does not close, the upstream template-influence and lifetime/
capacity questions. Full census:
`results/applekeystore_record_provenance_2026-11-27.md`.

## 5. Verdicts

| Review scope | 24A446 | 24B156 | Verdict basis |
|---|---|---|---|
| Formation of `w1 = 0x1000` | CLEAN_NEGATIVE | CLEAN_NEGATIVE | Instruction immediate; not caller-controlled. |
| Descriptor vtable `+0xe8` mapping call | Resolved, contract OPEN | Resolved, contract OPEN | Implementation uses descriptor length and offset zero; object lifetime and capacity remain unresolved. |
| Post-map `+0x78` and `+0x88` calls | OPEN | OPEN | Returned source pointer and length remain object-derived. |
| Selector fragments 101, 162, and 168 | No delta | No delta | Normalized A/B sequences are identical; no new version-diff bug. |
| First OSData destination field | Scoped positive for internal ownership | Scoped positive for internal ownership | Destination comes from the new object's internal `+0x18` field. |
| Complete out-of-line descriptor path | OPEN | OPEN | Immediate constructor/parser inputs are internally sourced and no direct descriptor dataflow was found; source ownership, lifetime, upstream template influence, independent length-to-capacity proof, downstream descriptor-table span, and external influence remain incomplete. |
| Arbitrary kernel read/write | NOT DEMONSTRATED | NOT DEMONSTRATED | No caller-selected kernel address or value was observed. |

This receipt does not establish a vulnerability, a stable disclosure, or an
arbitrary kernel read/write primitive. No exploit was built. No device API was
called. No iOS image was installed, flashed, restored, updated, or rebooted.

## 6. Reproduction boundary

The review uses the pinned artifacts above and the existing read-only
disassembly helpers:

```text
/Users/USER/.codex/plugins/cache/claude-cowork/reverse-engineering/2.2.3/skills/reverse-engineering/scripts/check_tools.py --task ios
/opt/homebrew/bin/python3 ../lab/kc/desc_read_scan.py <kernelcache> --slots 0xe8
```

The tooling receipt remains `21/66` known tools and `4/5` iOS tools. The only
missing optional tool is `class-dump`.

