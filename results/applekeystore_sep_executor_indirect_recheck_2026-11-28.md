<!--
[INPUT]: hash-pinned 24A446 and 24B156 kernelcaches, the selector-112
        receipt, and the four remaining AppleSEPKeyStore executor families.
[OUTPUT]: a bounded comparison of callback record sizes, stack-source
          initialization, and the unresolved authenticated callback contract.
[POS]: host-only follow-up to the AppleSEPKeyStore selector and parser leads.
       It closes only the reviewed fixed-size and local-stack-source questions.
-->

# AppleSEPKeyStore residual executor indirect-call recheck — 2026-11-28

Date: 2026-11-28
Scope: host-only static comparison of iOS 27.0.1 `24A446` and iOS 27.2.1
`24B156`. No MiPhone I/O, installation, recovery, firmware operation, or
trigger construction was performed.

## Result

The four residual AppleSEPKeyStore executor families retain the same indirect
call shape in both pinned builds. Each reviewed callback passes a build-fixed
record size. None of the reviewed call sites forwards a caller-selected
length directly to the authenticated callback.

| Family | 24A446 | 24B156 | Callback contract observed |
|---|---:|---:|---|
| Fixed record A | `0xfffffff0091982e4` | `0xfffffff0091d1540` | One `blraa` site; fixed length `0x40` |
| Fixed record B | `0xfffffff009198730` | `0xfffffff0091d198c` | Two `blraa` sites; fixed length `0x42` |
| Fixed record C | `0xfffffff009198d94` | `0xfffffff0091d1ff0` | Two `blraa` sites; fixed length `0x48` |
| Stack-record family | `0xfffffff009179520` | `0xfffffff0091b2718` | Two `blraa` sites; fixed length `0x44` and `x2 = sp` |

The relative call offsets and the fixed lengths are identical across the two
builds. The callback uses the authenticated `blraa` form with the same visible
modifier setup. The stripped images do not identify the provider target or
prove the complete callback contract.

## Local source and length checks

The first three families construct their records in the local executor frame,
then pass the fixed callback size. The stack-record family clears its local
record area before passing `x2 = sp` and `w1 = 0x44`. The reviewed paths do not
show a variable callback length, a copy length derived from the incoming
command, or a direct caller-selected kernel destination.

This is a scoped result. The callback target is held in a register that is
authenticated at the call. The callback body, provider registration, object
ownership, source capacity, lifetime, and downstream SEP parser contract are
outside this direct call-site proof.

## Disposition

| Question | Result |
|---|---|
| Variable or caller-controlled callback length | **Scoped clean negative.** The reviewed sites use fixed lengths `0x40`, `0x42`, `0x48`, and `0x44`. |
| Uninitialized local stack record in the reviewed `0x44` family | **Scoped clean negative.** The local source area is cleared before the callback. |
| Direct unchecked pointer/length dereference in these executor bodies | **Not observed in the reviewed instructions.** |
| Authenticated provider identity and callback implementation | **OPEN.** The stripped images do not resolve the complete indirect contract. |
| Source capacity, object lifetime, and downstream SEP parsing | **OPEN.** These require the provider and parser bodies, not only the call sites. |
| Arbitrary kernel read or write | **None demonstrated.** |

**Verdict: scoped clean negative for the reviewed fixed-size callback and local
stack-source questions; preserve the authenticated provider, object contract,
downstream parser, and indirect-dispatch boundaries as OPEN.** This recheck
adds no new kernel R/W evidence.

## Verification

- Build pins: A446 `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71`;
  B156 `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4`.
- Function boundaries: decoded from each build's `LC_FUNCTION_STARTS`.
- Review mode: host-only, read-only, ARM64e disassembly comparison.
- Tool precheck: iOS toolbox check passed with `4/5` required tools present;
  the absent `class-dump` tool is not needed for this review.
- Input verification: `verify_inputs.sh` passed.
- Device state: MiPhone remained connected and untouched.
- No source file, firmware state, device state, or trigger artifact was changed.

## Taste self-check

- The fixed-size result is not promoted to a global provider or parser proof.
- The unresolved callback identity is preserved instead of treated as a clean
  reachability negative.
- No exploit payload, kernel address, or escalation procedure is included.

