<!--
[INPUT]: 24A446 and 24B156 decompressed kernelcaches, the 24A446 byte-index
        reachability receipt, and the IONVMeFamily selector-6 call path.
[OUTPUT]: build-pinned index-site disassembly, table provenance, field-writer
          search, and separate robustness, app-control, and runtime verdicts.
[POS]: host-only follow-up to the reachable IONVMe byte-index lead. It does
       not claim that an unchecked hardware field is an app-controlled R/W
       primitive.
-->

# IONVMe flash-type index recheck — 24A446 vs 24B156

Date: 2026-11-27  
Scope: host-only static analysis. No MiPhone I/O, installation, recovery, or
firmware operation was performed.

## Site and build comparison

The primary unbounded-index sequence is structurally unchanged:

```asm
; 24A446
0xfffffff009ae5c48: ldrb w8, [x0, #0xc1c]
0xfffffff009ae5c4c: adrp x28, 0xfffffff00803a000
0xfffffff009ae5c50: add  x28, x28, #0xad8
0xfffffff009ae5c54: ldr  x22, [x28, x8, lsl #3]

; 24B156
0xfffffff009b22de8: ldrb w8, [x0, #0xc1c]
0xfffffff009b22dec: adrp x28, 0xfffffff008048000
0xfffffff009b22df0: add  x28, x28, #0x148
0xfffffff009b22df4: ldr  x22, [x28, x8, lsl #3]
```

The index is an 8-bit field. The primary sequence has no comparison, mask,
or range clamp between the field load and the table load.

The table addresses are:

| Build | Table VA | Contents observed |
|---|---:|---|
| 24A446 | `0xfffffff00803aad8` | 37 valid diagnostic-name pointers at indices 0–36, followed by an adjacent non-string pointer |
| 24B156 | `0xfffffff008048148` | Same 37-name layout and adjacent non-string pointer, with relocated strings |

The valid names include `S3E`, `S1X`, `S4E`, `S5E`, `S6E`, `1x`, `3d-v2`,
`BiCS 4`, lithography names, NAND vendors, and `slc`/`mlc`/`tlc`/`pmlc`.
The table is therefore a fixed diagnostic-name table, not a user-provided
buffer or a kernel object table.

The same function contains a separate field read at:

| Build | Read | Guard |
|---|---:|---|
| 24A446 | `0xfffffff009ae5db0` | `cmp w10, #4` followed by conditional branches before the table load |
| 24B156 | `0xfffffff009b22f50` | Same bounded shape |

That second read is not the primary unbounded site.

## Field provenance and write search

The primary function starts at `0xfffffff009ae5ad0` in 24A446 and
`0xfffffff009b22c70` in 24B156. In both builds, the object pointer used for
the field load comes from the internal callback result in `x0`; the function
then reads object state at `+0xc1c` and uses the byte as a table index.

The IONVMeFamily `__text` scan found exactly two `ldrb` reads of `+0xc1c` in
each image. It found:

- zero direct `str* [base, #0xc1c]` stores;
- zero `add/sub ..., #0xc1c` address-form sites; and
- no caller-selected pointer or length in the primary table load.

This establishes that the reviewed IONVMeFamily code does not provide an app
setter for the index field. The upstream hardware or firmware producer is
outside this exact kext-local writer search and remains a residual provenance
question.

## App reachability versus app control

The existing reachability receipt re-decoded a direct path from the
uid-501-openable `AppleEmbeddedNVMeTemperatureSensor` selector 6 to the
24A446 function `0xfffffff009ae5ad0`, through handler
`0xfffffff009afc6e0`. That proves control reachability of the function. It
does not prove that selector 6 supplies or changes the `+0xc1c` field.

The field is used as hardware identification state in the reviewed path. No
store from a scalar input, structure input, or user pointer reaches it. No
caller-selected address is used as the table base or table entry source.

## Tooling gate

The reverse-engineering tool check ran before and after this static pass:

`python3 /Users/USER/.codex/plugins/cache/claude-cowork/reverse-engineering/2.2.3/skills/reverse-engineering/scripts/check_tools.py --task ios`

Both checks reported 4/5 iOS tools present. `plutil`, `codesign`, `otool`, and
`lipo` were available. `class-dump` was absent and was not needed for this
kernelcache-only ARM64 disassembly.

The interpreter check after the pass reported:

- `/usr/bin/python3`: Capstone 5.0.7 available; NumPy and `fontTools` absent.
- `/opt/homebrew/bin/python3`: Capstone 5.0.7 and NumPy 2.5.4 available;
  `fontTools` absent.

The static pass used the Homebrew Python environment with Capstone. No missing
module affected this audit.

## Verdicts

| Question | 24A446 | 24B156 | Evidence boundary |
|---|---|---|---|
| Unchecked byte-index robustness defect | CLEAN_POSITIVE | CLEAN_POSITIVE | The primary `ldrb` value reaches an unguarded scaled table load. |
| App-controlled index from the reviewed IONVMe path | CLEAN_NEGATIVE | CLEAN_NEGATIVE | No field writer or user-data flow was found in the kext-local path. |
| Caller-selected kernel source or destination | CLEAN_NEGATIVE | CLEAN_NEGATIVE | The base is a fixed table and the result is used as a diagnostic value. |
| Stable address-selected `kread` or `kwrite` | CLEAN_NEGATIVE | CLEAN_NEGATIVE | No address or value selection reaches a kernel memory primitive. |
| Hardware-invalid-value crash/DoS behavior | OPEN | OPEN | No device-side hardware fault injection was performed. |
| Upstream writer outside IONVMeFamily | OPEN | OPEN | The kext-local scan does not prove every external producer. |

Bottom line: this is a real static robustness defect that remains present in
24B156, but the available evidence does not turn it into an app-controlled
kernel read/write primitive. The exact app-facing R/W question is a clean
negative; the hardware-invalid runtime behavior and external producer chain
remain open and are not being closed by this report.

