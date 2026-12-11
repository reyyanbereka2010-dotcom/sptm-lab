<!--
[INPUT]: hash-pinned 24A446 and 24B156 kernelcaches, the AppleKeyStore
        selector-112 static review, and the existing parser and builder
        receipts.
[OUTPUT]: a conservative direct-dereference classification for the reviewed
          selector-112 marshalling and shared submit boundaries.
[POS]: host-only follow-up to the AppleKeyStore and parser leads. It records
       scoped clean negatives and preserves authenticated provider and SEP
       parser boundaries as OPEN.
-->

# AppleKeyStore selector-112 direct-dereference recheck — 2026-11-28

Date: 2026-11-28
Scope: host-only static analysis of iOS 27.0.1 `24A446` and iOS 27.2.1
`24B156`. No MiPhone I/O, installation, recovery, firmware operation, or
trigger construction was performed.

## Result

The independent review compared the selector-112 builder, its generic
marshalling executor, the resolved terminal body, and the shared SEP submit
core in both pinned builds.

| Boundary | Result |
|---|---|
| Selector-112 input-size validation | **Scoped clean negative.** The reviewed builder enforces its fixed input-size contract. |
| Local pointer/length record construction | **Scoped clean negative at the reviewed instructions.** The values are copied into an internal record. |
| Generic executor direct dereference of the parsed pair | **Scoped clean negative.** The reviewed body forwards the record through an authenticated callback instead of directly using the pair as an unchecked memory access. |
| Terminal body direct arbitrary pointer/length use | **Scoped clean negative.** The reviewed body uses fixed callback sizes and does not expose a caller-selected kernel destination in the direct path. |
| Shared submit-core direct access through the incoming command pointer | **Scoped clean negative.** The reviewed body forwards the saved value through authenticated indirect calls and has no direct dereference of the incoming pointer in the inspected instructions. |
| Authenticated provider callback and downstream SEP command processing | **OPEN.** The callback bodies and downstream parser contracts were not globally closed. |
| Selector-112-to-terminal identity through indirect dispatch | **OPEN.** The stripped images do not prove that the reviewed terminal body is the selector-112 terminal for every path. |
| Arbitrary kernel read/write | **None demonstrated.** |

## Conservative disposition

This review narrows the selector-112 lead. It does not establish a complete
source-capacity, ownership, lifetime, or provider contract for every indirect
path. It also does not show a caller-controlled kernel address/value pair.

**Verdict: scoped clean negative for direct unchecked pointer/length use in the
reviewed bodies; preserve the provider, parser, and indirect-dispatch
boundaries as OPEN.**

## Verification

- Build pins: A446 `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71`;
  B156 `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4`.
- Review mode: host-only, read-only, static comparison.
- No source file, device state, firmware state, or trigger artifact was changed.
- No arbitrary kernel read/write primitive was built or tested.

