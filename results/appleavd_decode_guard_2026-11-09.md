# AppleAVD decode-command guard — 2026-11-09

Target: iPhone SE (3rd generation), `iPhone14,6` / A15 / iOS 27.0.1
(`24A446`). Comparison: `24A446` → `24B119`.

## Verdict

This is the strongest new kernel-memory-safety candidate from the small-driver
follow-up, but it is **not a verified kernel read/write primitive**.

Confidence: **Medium** for a real bounds-hardening change; **Low-to-medium**
for the exact pre-patch bug class because the function was substantially
rewritten between builds.

## Static delta

The changed function is an AppleAVD internal helper identified by its nearby
strings as `processFrameDone`:

```text
24A446  0xfffffff0083a48b0  272 instructions
24B119  0xfffffff0083ccf50  294 instructions
```

The 24A446 body consumes a frame/command pointer in `x23`, reads a pair of
32-bit values from it, and updates an internal fixed-width region. The visible
stores are preceded by a 0x40-byte span check for the local offset derived from
the low three bits of `w21`; that local store is not itself an arbitrary
caller-address write.

The 24B119 body adds a different internal queue/buffer path. In the new block
at `0xfffffff0083cd034`–`0xfffffff0083cd0b8`, it:

1. derives a ring-slot offset from `w21` and the internal `+0x3a0` array;
2. loads and clears the slot's buffer pointer;
3. rejects a wrapping `w8 + w24` length calculation;
4. compares the resulting end against the buffer extent at `[buffer+0x2c]`;
5. caps the transfer length at `0x40`; and
6. calls the internal consumer with `buffer+8+w8` and the bounded length.

That is a recognizable source-buffer range/overflow guard. It supports a
security-hardening interpretation, but because the surrounding layout and
control flow changed, the diff alone does not prove that every pre-patch
execution had an out-of-bounds read or that the old path exposed an
attacker-controlled length.

## Callers and reachability

The A446 AppleAVD method table gives the exact external attribution:

```text
table: 0xfffffff007cf3080
selector 2: function 0xfffffff0083a3b40
struct input: 2888 bytes
struct output: 4 bytes
async: no
```

The selector-2 thunk is only four instructions: it loads the standard
`IOExternalMethodArguments` fields `structureInput` (`args+0x30`) and
`structureOutput` (`args+0x58`), then tail-branches to
`createAndSubmitDecodeCMD`. Those are argument-descriptor fields, not offsets
inside the 2,888-byte user structure. The A446 handler reads the copied input
through `+0xb41`, inside the declared `0xb48` bytes, and writes only the
framework-owned 4-byte result. This proves the helper has a structured
external method entry point in the kernelcache, but not that a sandboxed app
can open the service or supply meaningful pointers through it. The exact
field/index provenance is recorded in
`results/appleavd_selector2_provenance_2026-11-09.md`.

Direct A446 call sites are in:

```text
0xfffffff00837a198  dropDecodeCommand
0xfffffff00837d16c  avdOutbox0ISR
0xfffffff0083a8268  createAndSubmitDecodeCMD
0xfffffff0083a85c8  createAndSubmitDecodeCMD
```

The names come from the local string-resolution tooling, not symbols supplied
by Apple. They place the helper on the hardware-decoder command/ISR path. A
direct `AppleAVD` IOKit open is entitlement-gated (`kIOReturnNotPrivileged`),
so selector 2 is not a direct sandboxed user-client door. Separately, the existing
VideoToolbox evidence establishes that hardware H.264 decoding runs outside
the helper process and reaches an out-of-process decoder path; it does not
prove that a sandbox-controlled bitstream reaches this exact kernel helper or
the guarded `w8/w24` fields.

## Existing device evidence

No new MiPhone run was needed. The existing bounded decoder work is the better
non-destructive oracle:

- the hardware decoder was selected rather than software fallback;
- the multi-field round reached normal decode/error handling with no timeout or
  new crash report; and
- the existing 24A446 logs record typed `kVTVideoDecoderBadDataErr` rejections,
  not a kernel panic, pointer disclosure, or integrity change.

Those results are a negative for the tested corpus, not proof that the guard is
unreachable. They also do not justify deliberately malformed command-state
construction or crash pressure.

## KRW assessment

The new code performs internal pointer loads and a bounded internal transfer;
it does not expose an app-chosen destination, arbitrary length, or indirect
call target. The candidate is therefore:

```text
kernel memory-safety hardening candidate: YES
confirmed A15 sandbox trigger:             NO
confirmed OOB behavior:                    NO
confirmed kernel read/write:               NO
```

Next static target: trace the producers of the `x20+0x12c` command index and
`x27+0xd80/d84` buffer/length fields through `createAndSubmitDecodeCMD`, then
correlate them with the VideoToolbox command encoding. Stop if the fields are
hardware-owned or normalized before the kernel boundary.

