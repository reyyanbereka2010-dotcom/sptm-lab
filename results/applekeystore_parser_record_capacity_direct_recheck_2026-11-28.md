<!--
[INPUT]: hash-pinned 24A446 and 24B156 kernelcaches, the selector-112
        builder receipt, and the direct caller census for the parser wrapper.
[OUTPUT]: a direct-caller source-capacity and record-span classification for
          the fixed parser wrapper and the selector-112 path.
[POS]: host-only follow-up to the AppleSEPKeyStore parser lead. It closes
       only direct caller record construction and preserves indirect-entry,
       provider, ownership, lifetime, and downstream parser questions as OPEN.
-->

# AppleSEPKeyStore parser record-capacity direct recheck — 2026-11-28

Date: 2026-11-28
Scope: host-only static comparison of iOS 27.0.1 `24A446` and iOS 27.2.1
`24B156`. No MiPhone I/O, installation, recovery, firmware operation, or
trigger construction was performed.

## Result

The reviewed parser wrapper has a fixed record layout. It reads a flag word at
the record base and, on the flagged branches, reads two fixed 16-byte fields
at offsets `+0x04` and `+0x14`. The selector-112 direct caller does not pass a
caller-owned buffer to this interface. It passes a stack-local record, and the
preceding helper writes the complete record span before the parser call.

The A446 and B156 shapes match. The direct caller census found 17 direct
`BL` callers to the wrapper in each build, plus one direct internal branch
reference. Sixteen of the direct `BL` callers pass stack- or frame-relative
records. The selector-112 builder is the one relevant input path: it passes
`sp + 0x10`. The remaining non-stack-looking direct caller passes a null
record and reaches the wrapper's null-failure path.

## Selector-112 record construction

The selector-112 builder performs its fixed input-size check before building
the local record. It then:

1. initializes the local record area;
2. calls the internal record builder;
3. writes two 16-byte fields into the local record at offsets `+0x04` and
   `+0x14`;
4. returns the associated length through a separate local word; and
5. passes the local record pointer to the parser wrapper.

The output record therefore covers offsets `[0x00, 0x24)`. The helper writes
the two 16-byte fields through the local pointer and does not use a caller
selected length to extend either write. The parser wrapper consumes the same
fixed offsets and does not read past the constructed record on this direct
path.

| Boundary | 24A446 | 24B156 | Result |
|---|---:|---:|---|
| Selector-112 outer builder | `0xfffffff00918f990` | `0xfffffff0091c8bec` | Same normalized shape |
| Selector-112 local record passed to parser | `sp + 0x10` | `sp + 0x10` | Frame-local source |
| Fixed field 1 | `[record + 0x04, record + 0x14)` | same | 16 bytes |
| Fixed field 2 | `[record + 0x14, record + 0x24)` | same | 16 bytes |
| Parser wrapper | `0xfffffff00919bacc` | `0xfffffff0091d4e5c` | Same size and normalized shape |
| Parser input capacity on this path | local frame record | local frame record | Covers the fixed reads |

## Direct caller census

The direct callers were classified by the last argument definitions before the
parser call. The relevant result is:

| Caller class | A446 | B156 | Disposition |
|---|---:|---:|---|
| Stack- or frame-relative record in `x0` | 16 | 16 | Direct source-capacity negative for the reviewed fixed record shape |
| Null record in `x0` | 1 | 1 | Fails the parser's null check |
| Direct internal `B` reference | 1 | 1 | Reachability reference, not a direct call with a new record contract |
| Caller-selected external record proven | 0 | 0 | None in the direct census |

The direct census does not cover PAC-authenticated indirect entry, computed
dispatch, mid-function entry, or provider callbacks. It also does not prove
that every stack-local record has the same semantic ownership outside the
reviewed caller paths.

## Disposition

| Question | Result |
|---|---|
| Selector-112 parser source is a caller-owned external buffer | **Scoped clean negative.** The direct path passes a frame-local record. |
| Fixed parser field reads exceed the direct selector-112 record | **Scoped clean negative.** The helper constructs the full fixed span before the call. |
| Direct caller supplies a variable parser length | **Not observed.** The parser reads fixed offsets; the associated length is a separate bounded local output. |
| Indirect parser entry and provider registration | **OPEN.** The direct census does not cover those forms. |
| Object ownership, lifetime, and downstream parser capacity | **OPEN.** These require the indirect and downstream bodies. |
| Arbitrary kernel read or write | **None demonstrated.** |

**Verdict: scoped clean negative for direct caller record construction and the
selector-112 fixed-span question; preserve indirect-entry, provider,
ownership, lifetime, and downstream parser boundaries as OPEN.** This review
adds no kernel R/W evidence.

## Verification

- Build pins: A446 `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71`;
  B156 `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4`.
- Function boundaries: decoded from each build's `LC_FUNCTION_STARTS`.
- Review mode: host-only, read-only, ARM64e disassembly and direct-caller dataflow.
- Input verification: `verify_inputs.sh` passed before the review.
- Device state: MiPhone remained connected and untouched.
- No source file, firmware state, device state, or trigger artifact was changed.

## Taste self-check

- Direct stack-local provenance is not generalized to indirect dispatch.
- Fixed record capacity is not treated as proof of downstream parser safety.
- No exploit payload, kernel address, or escalation procedure is included.

