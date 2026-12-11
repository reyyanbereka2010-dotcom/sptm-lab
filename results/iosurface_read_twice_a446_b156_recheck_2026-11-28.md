<!--
[INPUT]: hash-pinned 24A446 and 24B156 kernelcaches; the existing A446
        IOSurface read-twice receipt; the A446/B156 selector-10 sink receipt;
        and the no-flash MiPhone reachability receipt.
[OUTPUT]: records whether the selector-10 validate-then-re-read shape changed
          between iOS 27.0.1 and iOS 27.2.1, and separates that static result
          from arbitrary kernel-read or kernel-write proof.
[POS]: host-only build-diff recheck for the IOSurface mapped-blob lead. It
      does not construct an input, run a trigger, or claim device reachability.
-->

# IOSurface selector-10 read-twice A/B recheck — 24A446 vs 24B156

## 1. Core implementation

This is a host-only, read-only comparison of the pinned iOS 27.0.1 and
iOS 27.2.1 kernelcaches. No device operation, input construction, install,
or firmware operation was performed.

The selector-10 worker remains present at the following build-local addresses:

| Build | Handler | Parser worker |
|---|---:|---:|
| 24A446 | `0xfffffff009c5f59c` | `0xfffffff009c62e90` |
| 24B156 | `0xfffffff009c9b784` | `0xfffffff009c9f078` |

The existing A/B sink comparison identifies the parser skeleton as equal after
build-local relocation. The focused disassembly confirms that the relevant
validation and subsequent string-copy sequence also remains in both builds.

## 2. Validate-then-re-read sequence

### 24A446

The parser checks the final byte of the mapped input range at
`0xfffffff009c62ef4`. If the byte is nonzero, the parser returns through its
error path. On the success path, it calls the string-construction helper at
`0xfffffff009c7042c`. That helper reaches the bounded string-length scan and
the subsequent kernel copy over the same mapped range.

### 24B156

The corresponding parser checks the final byte at
`0xfffffff009c9f0dc`. The success path then calls the corresponding
build-local string-construction helper at `0xfffffff009cac614`. The normalized
helper path retains the same length-scan and kernel-copy behavior.

The check is therefore not a one-time snapshot of the input. It is followed by
another read of the same mapped content. The length used by the later copy is
content-derived in the string helper, rather than being restricted to the
previously checked descriptor length.

## 3. Boundaries that remain closed

The A/B sink review still finds no direct store into the mapped input and no
caller-selected kernel destination in the selector-10 parser body. The output
copy uses an internal source and a capacity-checked output path. This recheck
does not change those scoped clean negatives.

The device reachability receipt also remains unchanged. The MiPhone sweep
stopped at the IOSurface dispatch gate with `0xe00002c2`, so the static window
was not observed in a device-positive call. The reachable AppleKeyStore OOL
path snapshot-copies its input into kernel-owned storage before parsing.

## 4. Verdict

| Question | Result |
|---|---|
| Did 24B156 remove the selector-10 read-twice shape? | **No.** |
| Is a static over-read condition present in both pinned builds? | **Yes, conditional on the live-mapping/lifetime contract.** |
| Was the selector-10 handler reached on MiPhone? | **No; the dispatch gate rejected the calls.** |
| Was an arbitrary kernel address selected or disclosed? | **No.** |
| Was arbitrary kernel read or write demonstrated? | **No.** |

Classification: **OPEN-UNREACHABLE STATIC OVER-READ LEAD**. This is a
build-diff confirmation of the existing lead, not a promotion to arbitrary
`kread` or `kwrite`.

## 5. Verification

- A446 input verification: `sh ../lab/verify_inputs.sh` passed before this
  analysis.
- The focused A446/B156 disassemblies were read from the pinned decompressed
  kernelcaches with `lab/kc/va_disasm.py`.
- MiPhone remained connected and untouched.
- No source, firmware, device, or trigger artifact was changed.

## 6. Taste self-check

- The unchanged instruction shape is not treated as a device exploit.
- A parser over-read is not treated as arbitrary kernel address read.
- The dispatch rejection is kept separate from the static build result.

