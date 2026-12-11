<!--
[INPUT]: hash-pinned 24A446 and 24B156 kernelcaches, the selector-112
        handler callsites, the two selector-112 builder layers, the generic
        authenticated executor, and the reviewed 0x44 terminal family.
[OUTPUT]: a bounded A446/B156 classification of callback argument-register
          provenance at the selector-112 indirect boundary.
[POS]: host-only follow-up to the AppleSEPKeyStore selector-112 and executor
       receipts. It preserves an unresolved ABI/provenance lead without
       treating it as a kernel read/write primitive.
-->

# AppleKeyStore selector-112 callback-argument provenance recheck — 2026-11-29

Date: 2026-11-29
Scope: host-only static comparison of iOS 27.0.1 `24A446` and iOS 27.2.1
`24B156`. No MiPhone I/O, installation, recovery, firmware operation, or
trigger construction was performed.

## Result

The selector-112 path has the same normalized shape in both pinned images.
The handler passes four explicit arguments to the outer builder. The outer
builder passes four explicit arguments to its inner builder. The inner builder
calls the record-to-pair helper at A446 `0xfffffff00919bacc` and B156
`0xfffffff0091d4e5c`, then loads `x5` and `w6` from the helper's local output
slots immediately before the generic authenticated executor call.

The helper reads only fixed `0x10`-byte fields at record offsets `+0x04` and
`+0x14` when the corresponding record flags are set, and writes the resulting
pair to the caller's local slots. The intervening A446 PAC-return helper
`0xfffffff0091767e0` and B156 helper `0xfffffff0091af9d8` return a signed
function pointer and do not modify `x5` or `x6`. This closes the direct
uninitialized-register question at the generic boundary for this caller path,
but it does not prove the complete upstream record contract.

The generic executor saves the pair into its local callback record. The
reviewed `0x44` terminal family loads its `x5` and `x6` arguments into
persistent locals and conditionally reads and writes through the `x6`-derived
slot. The stripped image does not prove that selector 112's operation-3
descriptor resolves to this terminal family, nor does it prove the complete
provider ABI, output-slot capacity, or object-lifetime contract.

| Boundary | 24A446 | 24B156 | Observation |
|---|---:|---:|---|
| Selector-112 handler → outer builder | `0xfffffff009172918` → `0xfffffff00918f990` | `0xfffffff0091abb10` → `0xfffffff0091c8bec` | `x0`–`x3` assigned at the callsite |
| Outer builder → inner builder | `0xfffffff00918fa54` → `0xfffffff00918f8a4` | `0xfffffff0091c8cac` → `0xfffffff0091c8b00` | `x4` is assigned; the inner builder owns the record-to-pair step |
| Inner builder → generic executor | `0xfffffff00918f8e8` / `0xfffffff00918f90c` / `0xfffffff00918f924` | `0xfffffff0091c8b44` / `0xfffffff0091c8b68` / `0xfffffff0091c8b80` | The helper writes local pair slots; `ldr x5`/`ldr w6` loads them, the PAC helper preserves them, and the call sets `x0`, `x1=0`, `x2`, `w3=3`, `x4`, `x7=0` |
| Generic executor saves callback inputs | `0xfffffff009199198`–`0xfffffff0091991a4` | `0xfffffff0091d23f4`–`0xfffffff0091d2400` | `x5` and `w6` enter the local callback record from the internal parser pair, not from raw incoming registers |
| Reviewed `0x44` terminal family | `0xfffffff009179520` | `0xfffffff0091b2718` | `x22=x5`, `x19=x6`; local record is cleared; callback length is fixed at `0x44` |

## Evidence in the reviewed terminal family

Both builds clear the local record before the authenticated provider call.
Both pass `x0=x21`, `w1=0x44`, and `x2=sp` at the two `blraa` sites. The family
does not use a variable callback length.

The family also has a separate output-slot contract that is not closed by the
fixed-length result. If `x19` is non-null, it loads one 64-bit value from
`[x19]` before the callback and stores the returned local value back to
`[x19]` after a successful callback. In A446 these instructions are at
`0xfffffff00917960c` and `0xfffffff009179638`. In B156 they are at
`0xfffffff0091b2804` and `0xfffffff0091b2830`.

This is not, by itself, an arbitrary kernel write. The source of `x6`, the
meaning of the output slot, the descriptor-to-terminal identity, the provider
registration, and the lifetime and capacity contract are not established in
the stripped images.

## Disposition

| Question | Result |
|---|---|
| Variable callback length in the reviewed `0x44` family | **Scoped clean negative.** The family passes fixed length `0x44`. |
| Uninitialized local stack record in the reviewed family | **Scoped clean negative.** The `0x160`-byte frame and callback record are cleared before dispatch. |
| Selector-112 operation-3 callback identity | **OPEN.** The stripped descriptor and indirect provider path do not prove that it is the reviewed family. |
| Selector-112 `x5`/`x6` initialization and direct source provenance at the generic boundary | **Scoped clean negative.** The record-to-pair helper writes local output slots, the inner builder loads `x5`/`w6`, and the PAC-return helper preserves them before the generic executor call. This closes the direct uninitialized-register question for this caller path, not the complete upstream record contract. |
| Selector-112 operation-3 callback identity and provider ABI | **OPEN.** The stripped descriptor and indirect provider path do not prove the terminal identity or the complete callback contract. |
| Terminal-family output-slot source and capacity | **OPEN.** The `x6`-derived slot is not tied to a caller-owned or kernel-owned object by this pass. |
| Confirmed OOB, disclosure, arbitrary kernel read, or arbitrary kernel write | **None demonstrated.** |

**Verdict: Scoped clean negative for direct `x5`/`w6` initialization and
internal parser-pair provenance at the generic boundary; provider mapping,
output-slot source/capacity/lifetime, and downstream parser semantics remain
OPEN.** Keep the broader branch for later investigation. Do not promote it to
a vulnerability or a kernel R/W primitive without an exact descriptor/provider
mapping and a proven attacker-controlled destination, capacity, and lifetime
contract.

## Verification

- Build pins: A446 `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71`;
  B156 `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4`.
- Review mode: host-only, read-only, ARM64e disassembly and register-dataflow
  comparison.
- Device state: MiPhone remained connected and untouched.
- No source file, firmware state, device state, or trigger artifact was
  changed.

## Taste self-check

- The fixed `0x44` length and cleared local frame remain scoped negatives.
- The internal `x5`/`w6` pair is not treated as attacker-controlled, and the
  direct uninitialized-register question is closed only for this caller path.
- The conditional `[x19]` store is not treated as arbitrary kernel write.
- No exploit payload, kernel address, or escalation procedure is included.

