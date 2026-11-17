# AppleAVD selector-2 provenance audit — 2026-11-09

Target: iPhone14,6 / A15 / iOS 27.0.1 (`24A446`). This is a static,
non-destructive follow-up to the AppleAVD 24A446→24B119 guard diff.

## External argument flow

The A446 method table declares selector 2 as `structIn=2888`,
`structOut=4`, synchronous. Its thunk at `0xfffffff0083a3b40` reads the
standard `IOExternalMethodArguments` fields:

```text
ldr x1, [x2, #0x30]   ; structureInput
ldr x2, [x2, #0x58]   ; structureOutput
b   0xfffffff0083a800c ; createAndSubmitDecodeCMD
```

Therefore `+0x30` and `+0x58` are fields of the kernel argument descriptor,
not attacker-supplied offsets inside the 2,888-byte structure. The handler
uses the copied input as `x20` and the output buffer as `x21`.

## Input-field audit

The A446 `createAndSubmitDecodeCMD` body reads structure-input offsets from
`0x8` through `0xb41`; the largest observed access is the byte at `+0xb41`,
inside the declared `0xb48` (2,888-byte) input. It does not store through
`x20`. The only direct output write is:

```text
mov w22, #0x13b
str w22, [x21]
```

which writes the 4-byte result required by the method table.

The input field at `+0x12c` influences the downstream frame index. In the
reviewed code it is reduced to a nine-entry ring slot before the internal
store at `client+0x3a0+slot*8`; it is not used as an unbounded byte offset.
The downstream `processFrameDone` state index is masked with `0xf` before
selecting the internal record at `client+0x140 + index*0xe50`.

The input fields at `+0xa8` and `+0x10` feed list-lookup helpers
`0xfffffff0083ada4c` and `0xfffffff0083ad9d4`, which compare those values
against existing internal record keys. A match returns an existing internal
object (or NULL); the helpers do not dereference the raw input value as a
pointer and do not turn it into an arbitrary destination.

## Security interpretation

The 24B119 rewrite still looks like real source-buffer bounds hardening in
`processFrameDone`: it clears the ring pointer, checks `offset+length` for
wrap, compares the end with `[buffer+0x2c]`, caps the transfer at `0x40`, and
only then calls the internal consumer. The A446→B119 diff does not establish
that a sandbox-controlled value can select an arbitrary kernel address or
length.

Direct `AppleAVD` opening on the measured SE 3 remains
`kIOReturnNotPrivileged`. Existing VideoToolbox decode evidence exercises an
out-of-process hardware path but does not prove that this private selector's
fields are app-controlled.

**Result:** kernel memory-safety hardening lead; exact old OOB behavior
unproven; no pointer disclosure; no attacker-controlled destination/value;
no kread/kwrite. No new MiPhone test is justified by this provenance result.
