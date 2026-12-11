<!--
[INPUT]: hash-pinned 24A446 and 24B156 kernelcaches, the selector-112
        receipt, and the residual AppleSEPKeyStore submit-core function.
[OUTPUT]: a bounded CFG and dataflow disposition for the apparent masked
          callback-length site in the shared submit core.
[POS]: host-only follow-up to the AppleSEPKeyStore provider and parser leads.
       It closes only the reviewed apparent length path and preserves the
       remaining indirect-provider contracts as OPEN.
-->

# AppleSEPKeyStore submit-core length recheck — 2026-11-28

Date: 2026-11-28
Scope: host-only static comparison of iOS 27.0.1 `24A446` and iOS 27.2.1
`24B156`. No MiPhone I/O, installation, recovery, firmware operation, or
trigger construction was performed.

## Result

The shared AppleSEPKeyStore submit-core function is the same size in both
pinned builds and has the same 22 authenticated indirect-call sites by
relative position. One site appeared to pass a variable callback length:
the code masks a local value into the callback's `w1` argument and checks that
value against `0x14` only after the callback returns.

The direct CFG and register-def review narrow that apparent lead. The call
block has one direct incoming conditional edge in the reviewed function. That
edge is taken only when the preceding status value equals one. On that path,
the source register used to form the callback length was explicitly set to
zero earlier in the same function and has no intervening write before the
call. The callback therefore receives zero at this reviewed entry, not a
caller-selected large length.

| Question | 24A446 | 24B156 | Result |
|---|---:|---:|---|
| Submit-core function size | `0xeec` | `0xeec` | Same |
| Authenticated indirect-call count | `22` | `22` | Same relative layout |
| Apparent masked-length site | relative `+0x808` | relative `+0x808` | Same instruction shape |
| Direct incoming edge to the call block | one conditional edge | one conditional edge | `status == 1` path only |
| Value copied into the length register on that edge | local counter initialized to zero | local counter initialized to zero | `0` at the reviewed call |
| Post-call comparison | `cmp w21, #0x14` | `cmp w21, #0x14` | Does not establish a pre-call attacker-controlled length |

## Scope limits

This closes only the apparent masked-length path. It does not identify every
provider behind the authenticated indirect calls. It does not prove the
capacity, ownership, lifetime, or parser contract of provider-supplied
objects. It does not classify every indirect callback argument or every
downstream SEP command builder.

## Disposition

| Boundary | Result |
|---|---|
| Caller-controlled large length at the reviewed masked-length site | **Scoped clean negative.** The direct entry path supplies the zero-initialized local value. |
| Pre-call length validation for unrelated provider callbacks | **OPEN.** This receipt does not generalize the result to the other indirect calls. |
| Provider identity and downstream SEP parsing | **OPEN.** The stripped images do not resolve the complete indirect contract. |
| Arbitrary kernel read or write | **None demonstrated.** |

**Verdict: the apparent submit-core length lead is a scoped clean negative on
the reviewed direct CFG; preserve the remaining provider and downstream parser
boundaries as OPEN.** This recheck adds no kernel R/W evidence.

## Verification

- Build pins: A446 `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71`;
  B156 `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4`.
- Function boundaries: decoded from each build's `LC_FUNCTION_STARTS`.
- Review mode: host-only, read-only, ARM64e disassembly and direct-CFG review.
- Input verification: `verify_inputs.sh` passed before the review.
- Device state: MiPhone remained connected and untouched.
- No source file, firmware state, device state, or trigger artifact was changed.

## Taste self-check

- The post-call comparison was not misreported as a pre-call bounds check.
- The single direct edge was not generalized to all indirect dispatch forms.
- No exploit payload, kernel address, or escalation procedure is included.

