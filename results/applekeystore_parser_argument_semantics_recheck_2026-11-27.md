<!--
[INPUT]: hash-pinned 24A446 and 24B156 kernelcaches, the normalized parser
        disassembly, the AMFI authenticated getter paths, and the matching
        AppleSEPKeyStore 0x8000 constructor traces.
[OUTPUT]: separates the parser's numeric span argument from the same-offset
          fields in unrelated internal record shapes.
[POS]: host-only argument-semantics receipt for the AppleSEPKeyStore parser
       lead. It corrects field-name overloading without claiming a kernel
       read/write primitive.
-->

# AppleSEPKeyStore parser argument semantics recheck — 2026-11-27

Date: 2026-11-27  
Baseline: iOS 27.0.1 build `24A446`  
Comparison: iOS 27.2.1 build `24B156`  
Mode: host-only static analysis; no device operation

## Parser interface

The parser family is `0xfffffff00a7a5fcc` in 24A446 and
`0xfffffff00a7e9a98` in 24B156. At the parser entry, `x0` is the record base
and `x1` is used as a numeric byte-span bound:

| Build | Span setup | Indexed-table bound | Record-end bound |
|---|---|---|---|
| 24A446 | `0xfffffff00a7a5fdc: add x9, x0, x1` and `0xfffffff00a7a6018: sub x13, x1, #8` | `0xfffffff00a7a6058: cmp x13, x14` | `0xfffffff00a7a6088: cmp x14, x9` |
| 24B156 | `0xfffffff00a7e9aa8: add x9, x0, x1` and `0xfffffff00a7e9ae4: sub x13, x1, #8` | `0xfffffff00a7e9b24: cmp x13, x14` | `0xfffffff00a7e9b54: cmp x14, x9` |

The parser computes the table entry as `base + 0xc + index * 8` and loads it
before the independent table-span comparison. Therefore the missing pre-load
table-span proof remains an open parser-bound condition in both builds.

## AMFI getter meaning

The AMFI callsites obtain parser arguments through authenticated core-kernel
field getters:

| Build | Parser source (`x0`) | Parser span-bound argument (`x1`) |
|---|---|---|
| 24A446 | `ldr x0, [object, #0x50]` | `ldr x0, [object, #0x40]` |
| 24B156 | `ldr x0, [object, #0x50]` | `ldr x0, [object, #0x40]` |

This proves the immediate field offsets used by the AMFI object. It does not
prove that every object with a `+0x40` field has the same field type, or that
the AMFI object was produced by the matching `0x8000` constructors.

## Constructor distinction

The matching `0x8000` constructors write a different internal record shape.
In both builds, the final constructor sequence is equivalent to:

```asm
mov x8, x0
str xzr, [x8, #0x38]!
str x8, [x0, #0x40]
```

The final store places `new_object + 0x38` into `new_object + 0x40`. That is
pointer-shaped self-relative list state, not a proven numeric parser span.
The constructor also copies the template's `+0x50` and `+0x40..+0x4f` bytes
before replacing the final `+0x40` value.

The same numeric offset therefore cannot be used to identify object types or
to infer that the constructor output is the AMFI parser object. The earlier
constructor census found no direct descriptor pointer or scanned encoded
non-text pointer reference to either matching constructor.

## Corrected disposition

| Question | Result |
|---|---|
| Is parser `x1` a numeric byte-span argument at the parser interface? | **Yes, from register use.** |
| Is every `object + 0x40` field proven to be that span? | **No.** Field semantics are object-type specific. |
| Does the `0x8000` constructor prove parser source capacity? | **No.** Its final `+0x40` value is pointer-shaped, and its `+0x50` source provenance remains internal. |
| Is the pre-load table-span check present? | **No.** It remains OPEN in both builds. |
| Is an app-reachable OOB, disclosure, `kread`, or `kwrite` demonstrated? | **No.** |

This correction removes an object-type assumption from the parser lead. It does
not close the lead, because the AMFI object's source capacity, ownership,
lifetime, construction path, and table-span relation remain unresolved.

No exploit code, device trigger, install, reboot, restore, flash, or firmware
operation was performed.

