# CVE-2026-112688 backboardd repository review — 2026-11-10

Target context: iPhone SE (3rd generation), A15, iOS 27.0.1 / 24A446.
Reviewed repository: https://github.com/0xjohnnydev/CVE-2026-112688-backboardd

## Verdict

The repository documents a credible **userspace memory-corruption path** in the
CoreMedia Dolby Vision RPU parser as consumed by QuartzCore/backboardd. The
saved-return-address overwrite is supported by a retained `EXC_ARM_PAC_FAIL`
record on iOS 27.1 / 24A94425, and the repository also reports a constrained
fixed-value write-1/readback experiment. The exact function-level mapping to
CVE-2026-112688 is still the authors' inference, not an Apple-confirmed
mapping.

This is **not a kernel read/write primitive**. The path crosses from an ordinary
app through CoreVideo/IOSurface and CoreAnimation into the launchd-owned
`backboardd` process. No IOKit user client, Mach trap, kernel pointer, kernel
copyout, or kernel-controlled destination is demonstrated.

Confidence: **high** that the evidence is userspace/backboardd memory
corruption on the tested build; **medium** that it is the exact CVE-112688
fix-site; **low** for SE 3 / 24A446 exploitability.

## Evidence reviewed

- The README states that a sixth Level-8 record changes the Level-10 count and
  causes a Level-10 record to be placed past a stack array. The retained crash
  has `backboardd` as the process, `launchd` as parent, LR
  `0x4141414141414141`, and PC at QuartzCore `retabsppc`.
- The repository's disassembly shows count-derived record addressing and stores
  into the Level-8/Level-10 record area. The QuartzCore disassembly shows the
  later `strb 1, [x8]` site used by the claimed constrained write-1.
- The fixed-byte receipt is internally consistent with a same-PID write run,
  but its zero-control comparison used a different daemon. Therefore it
  supports a limited write-1 claim, not an arbitrary write and not a verified
  zero-to-one transition in one process.
- The project includes `write-payload.bin` and `readback-payload.bin` as
  resources. Those modes intentionally perform cross-process memory effects and
  are not suitable for a non-destructive SE 3 validation run.

## A446/B119 and SE 3 compatibility

The local A446→B119 CoreMedia inventory shows the relevant symbol family:

- B119 adds `_hevcbridgeParseVdrDmDataPayloadExMetadataBlocks`.
- A446 contains the misspelled/older
  `_hevcbridgeParseVdrDmDataPayloadExMetadatatBlocks` entry, which disappears
  in B119.

This supports that the parser family exists in the A15 shared cache and that a
27.2-era change touched it. It does not prove that the repository's exact stack
layout, record count, QuartzCore offsets, or write-1 target applies to 24A446.
The public PoC hard-codes a QuartzCore UUID and build-specific offsets for
24A94425; it has no A446 calibration or SE 3 receipt. The existing local device
probe only established that `CMGetDMVersionLevelFromRPU` is exported/callable;
the incomplete 512-byte stub faulted in userspace and did not exercise the full
RPU vehicle.

The actual A446 CoreMedia image is available locally and gives a more precise
comparison. In `_hevcbridgeParseVdrDmDataPayloadExMetadatatBlocks`, A446:

- loads the Level-10 count from `[x23+0x334]`, skips the increment when the
  count is already greater than 3, but still computes the destination as
  `x21 + 0x7338 + 4 + count*0x1c` and stores the record; and
- loads the Level-8 count from `[x23+0x268]`, skips the increment when it is
  already greater than 4, but still computes `x21 + 0x726c + count*0x24` and
  stores the record.

In B119, the corresponding corrected symbol
`_hevcbridgeParseVdrDmDataPayloadExMetadataBlocks` changes those guards to
fail before the store when the count is out of range (`cmp #4; b.hs` for the
Level-10 path and `cmp #5; b.hs` for the Level-8 path). The invalid paths call
the function's cold error handlers and return through the normal failure path.
This is strong instruction-level evidence for the repository's parser/fix-site
family and for a pre-patch count-to-destination memory-safety bug, while still
being entirely userspace.

## Tooling audit

The harness has sensible build gating: it checks the loaded QuartzCore UUID,
rejects a target outside the selected 4 GiB range, validates the expected RPU
field before patching it, and recomputes the CRC. Those checks are calibration
guards, not proof that the target is writable or that the target remains valid
on another build. The source still depends on hard-coded bit offsets, payload
resources, and a QuartzCore-only UUID check; it must not be treated as an
A446-compatible adapter.

## Research disposition

| Claim | Status |
|---|---|
| Ordinary app can feed the CoreMedia/QuartzCore path | Confirmed on the repository's 24A94425 device; not independently confirmed on 24A446 |
| Userspace saved-LR corruption in backboardd | Confirmed by the retained PAC failure record on 24A94425 |
| Constrained write-1 in backboardd | Reported with same-PID evidence; limited and build-specific |
| Kernel pointer leak | Unsupported |
| Kernel read | Unsupported |
| Kernel write / KRW | Unsupported |
| SE 3 / A446 trigger | Unresolved |

Next safe static target: extract the A446 and B119 CoreMedia function bodies
around the `hevcbridgeParseVdrDmDataPayloadEx*` symbols and compare their
record-count arithmetic and destination layout. Do not port the fixed-byte
payload or use its write/readback modes on MiPhone.

