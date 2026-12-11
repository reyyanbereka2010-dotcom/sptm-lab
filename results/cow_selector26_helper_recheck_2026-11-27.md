<!--
[INPUT]: 24A446 selector-26 handler/parser disassembly, the 24B156 normalized
        selector comparison, the IOExternalMethodArguments ABI map, and the
        independent VM/COW helper-family receipt.
[OUTPUT]: exact destination and length provenance for the selector-26 output
          copy, with a bounded direct-kernel-write verdict.
[POS]: host-only follow-up to the IOSurface COW/OOL consumer review. It closes
       one indirect sink boundary and preserves unresolved source and COW
       impact questions.
-->

# IOSurface selector-26 helper recheck — output-copy boundary

Date: 2026-11-27  
Scope: host-only static analysis. No MiPhone I/O, installation, recovery,
firmware operation, or exploit construction was performed.

## Build pins

| Image | Build | Kernelcache |
|---|---|---|
| A | iOS 27.0.1, 24A446 | `lab/kc/kernel-24A446.decompressed` |
| B | iOS 27.2.1, 24B156 | `.analysis/27.2.1_24B156/kernel-24B156.decompressed` |

The existing A/B comparison shows the selector-26 wrapper and parser have the
same normalized instruction shape. This receipt resolves the A446 authenticated
veneer used by the parser's output-copy call.

## Register and field provenance

The selector-26 handler at `0xfffffff009c5fda0` loads the standard
`IOExternalMethodArguments` fields:

| Register or field | A446 evidence | Meaning at the parser call |
|---|---|---|
| `args + 0x30` | `ldr x23,[x2,#0x30]` | inline structure-input pointer before mapping |
| `args + 0x38` | `ldr w25,[x2,#0x38]` | structure-input size |
| `args + 0x40` | `ldr x0,[x2,#0x40]` | structure-input descriptor |
| `args + 0x58` | `ldr x24,[x2,#0x58]` | structure-output pointer |
| `args + 0x60` | `ldr w27,[x2,#0x60]` | structure-output capacity |

After the read-only map, the handler replaces `x23` with the mapped input
address. It calls the parser at `0xfffffff009c660d4` as:

```text
x0 = client object
x1 = mapped input address
x2 = structure-output pointer
x3 = input length
x4 = &structure-output capacity
```

The ABI field meanings are independently confirmed by the IOGPU dispatch audit,
which identifies `+0x30`, `+0x38`, `+0x40`, `+0x58`, and `+0x60` in the same
handler ABI.

## Resolved output-copy helper

The parser reaches this sequence at `0xfffffff009c66210`:

```text
ldr  w8, [x22]       ; current output capacity
cmp  w25, w8         ; returned object length versus capacity
b.ls ...             ; copy only when length fits
mov  x1, x0          ; internal object data pointer
mov  w2, w25         ; bounded returned length
mov  x0, x23         ; structure-output pointer
bl   0xfffffff009c705dc
str  w25, [x22]      ; report output length
```

The call target `0xfffffff009c705dc` is an authenticated veneer. Its GOT slot
is `0xfffffff00807b338`, containing `0x8011000003a80d30`, which resolves to
`0xfffffff00aa84d30` in the A446 image.

The resolved target is an overlap-safe three-argument memory-copy routine. It
uses the conventional `x0 = destination`, `x1 = source`, and `x2 = length`
contract. Its stores are ordinary copy stores. It has no indirect call, no
kernel-address selection, and no write-back into the mapped input.

The copy destination is the external-method `structureOutput` field. It is
not an arbitrary kernel destination. The parser also checks the returned
length against the caller-provided output capacity before the copy.

## Other selector-26 indirect calls

The first parser helper reads the mapped input and returns an internal object.
The object-construction veneer at `0xfffffff009c7022c` resolves to an
`OSMetaClass` factory. The string and symbol veneers at
`0xfffffff009c7042c`, `0xfffffff009c7043c`, and `0xfffffff009c7044c` resolve
to internal `OSString`/`OSSymbol` constructors.

The calls at `0xfffffff009c4a0f8` and `0xfffffff009c4a128` read or update an
authenticated internal object-length field. The update target is derived from
the internal object passed in `x0`; it is not the structure-output pointer.

The parser still has unresolved object and source contracts around the
internal value returned by the factory and its virtual methods. Those
contracts affect disclosure and parser robustness, but the reviewed output
copy does not establish a caller-selected kernel write.

## Verdict

| Question | Verdict |
|---|---|
| Does selector 26 write back into the mapped input? | **CLEAN NEGATIVE** for the reviewed handler, parser, and resolved copy target. |
| Does the resolved copy select an arbitrary kernel destination? | **CLEAN NEGATIVE.** The destination is the external-method structure-output field. |
| Is the output copy over-length? | **CLEAN NEGATIVE at this boundary.** The returned length is compared with output capacity before the copy. |
| Does selector 26 prove arbitrary kernel write? | **NO.** No kernel destination or kernel-address selection was found. |
| Does selector 26 prove arbitrary kernel read or stable disclosure? | **NO.** Internal source provenance and the broader COW effect remain unresolved. |
| Is the broader CVE-2026-112576 lead closed? | **NO.** The COW memory-integrity row remains OPEN. |

## Verification boundary

This receipt closes only the selector-26 output-copy boundary. It does not
close the remaining parser/object contracts, the broader VM/COW delta rows, or
the independent AppleSEP and copyout residuals.

No device action was justified by this bounded static result.

## Tooling receipt

- iOS tooling check: 21/66 known tools present and 4/5 iOS tools present.
- `class-dump` is absent. `plutil`, `codesign`, `otool`, and `lipo` are present.
- `sh ../lab/verify_inputs.sh` passed for the pinned SPTM inputs.
- The A446 target and GOT resolution were read from the hash-pinned image.
