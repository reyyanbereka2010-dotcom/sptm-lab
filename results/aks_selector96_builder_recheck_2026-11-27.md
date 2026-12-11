<!--
[INPUT]: the pinned 24A446 kernelcache, the AppleKeyStore selector census,
        the selector-96 handler, and the 24A446 AppleKeyStore deep audit.
[OUTPUT]: records the selector-96 input-length and internal stack-source
          recheck without claiming a complete SEP-command audit.
[POS]: host-only scoped negative for one AppleKeyStore builder boundary. It
       does not establish device reachability, kernel R/W, or a global parser
       closure.
-->

# AppleKeyStore selector 96 builder recheck — 24A446

Date: 2026-11-27  
Scope: host-only static analysis of iOS 27.0.1 build 24A446 on iPhone14,6.
No device I/O, installation, firmware operation, or trigger construction was
performed.

## Build pin

| Build | Kernelcache | SHA-256 |
|---|---|---|
| 24A446 | `../lab/kc/kernel-24A446.decompressed` | `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71` |

## Evidence

The selector-96 handler begins at `0xfffffff009170580`. Its entry checks the
expected structure-input shape and obtains the input through the common
AppleKeyStore OSData helper. It then obtains the first TLV element through the
bounded element helper before entering the downstream builder at
`0xfffffff00918f0f4`.

The builder performs these relevant checks and transformations:

1. It rejects a null first-element byte pointer.
2. It requires the first-element length to equal `0x10` before the builder
   continues (`0xfffffff00918f174`–`0xfffffff00918f17c`).
3. It passes the element byte pointer with a fixed `0x10` length to the
   internal record builder at `0xfffffff0091797e8`.
4. The record builder writes the pointer and the fixed length into a stack
   record after zeroing its local record area. It then serializes a fixed
   `0x90`-byte record from that initialized stack area.

The element length is not used as an unchecked copy length, table index, or
pointer offset in this reviewed path. The reviewed source coordinate is the
bounded OSData element, and the reviewed stack destination is initialized
before the fixed-size serialization.

## Verdict

**Scoped clean negative for selector 96’s input-length and stack-source
question on 24A446.** This recheck finds no input-driven over-read, caller-
selected kernel destination, kernel disclosure, `kread`, or `kwrite` at the
reviewed boundary.

This does not close the selector’s later authenticated callback, SEP command
semantics, or the separate AppleSEPKeyStore internal parser table-span lead.
Those boundaries remain OPEN until their source, destination, capacity, and
lifetime contracts are independently resolved.

## Verification

- The 24A446 kernel hash matches the pinned receipt.
- The iOS tooling gate passed with 4/5 required tools present.
- `sh ../lab/verify_inputs.sh` passed.
- `git diff --check` passed after the documentation update.

