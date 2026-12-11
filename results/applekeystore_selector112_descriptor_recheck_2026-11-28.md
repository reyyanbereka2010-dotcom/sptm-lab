<!--
[INPUT]: hash-pinned 24A446 and 24B156 kernelcaches, the selector-112
        builder receipt, and the shared SEP descriptor lookup.
[OUTPUT]: a bounded classification of selector-112 operation selection and
          authenticated descriptor lookup.
[POS]: host-only follow-up to the AppleSEPKeyStore provider lead. It closes
       only the direct operation-index and descriptor-table boundary.
-->

# AppleKeyStore selector-112 descriptor recheck — 2026-11-28

Date: 2026-11-28
Scope: host-only static comparison of iOS 27.0.1 `24A446` and iOS 27.2.1
`24B156`. No MiPhone I/O, installation, recovery, firmware operation, or
trigger construction was performed.

## Result

The shared AppleSEPKeyStore descriptor lookup uses the same bounded layout in
both pinned builds. The lookup rejects operation values above `0x61`, uses a
fixed `0x50`-byte descriptor stride, checks the 32-bit multiplication result,
and authenticates the selected callback before returning it.

The selector-112 builder supplies a fixed operation value of `3` to its
generic executor. The corresponding descriptor entry is present in both
builds and contains a nonzero authenticated callback pointer plus fixed
metadata. This proves table selection and pointer authentication, not the
behavior of the callback body.

| Boundary | A446 | B156 | Result |
|---|---:|---:|---|
| Descriptor lookup | `0xfffffff009179d84` | `0xfffffff0091b2f7c` | Same normalized shape |
| Maximum accepted operation | `0x61` | `0x61` | Values above it fail closed |
| Descriptor stride | `0x50` | `0x50` | Fixed |
| Selector-112 operation | `3` | `3` | Fixed builder value |
| Selected callback pointer | Nonzero, authenticated | Nonzero, authenticated | Provider body remains unresolved |

## Disposition

| Question | Result |
|---|---|
| Caller-controlled out-of-range descriptor index | **Scoped clean negative.** The lookup bounds the operation before indexing. |
| Unauthenticated callback dispatch | **Scoped clean negative at the lookup.** The selected pointer is authenticated before return. |
| Callback implementation and argument contract | **OPEN.** The stripped image does not close the provider body. |
| Object capacity, ownership, lifetime, and downstream SEP parsing | **OPEN.** These are separate from table selection. |
| Arbitrary kernel read or write | **None demonstrated.** |

**Verdict: scoped clean negative for selector-112 operation selection and
descriptor-table bounds; preserve the authenticated callback and downstream
parser boundaries as OPEN.** This recheck adds no kernel R/W evidence.

## Verification

- Build pins: A446 `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71`;
  B156 `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4`.
- Function boundaries: decoded from each build's `LC_FUNCTION_STARTS`.
- Review mode: host-only, read-only, ARM64e disassembly and data review.
- Input verification: `verify_inputs.sh` passed before the review.
- Device state: MiPhone remained connected and untouched.
- No source file, firmware state, device state, or trigger artifact was changed.

## Taste self-check

- Pointer authentication is not treated as proof that the callback body is
  safe.
- A bounded operation table is not treated as proof of downstream parser
  safety.
- No exploit payload, kernel address, or escalation procedure is included.

