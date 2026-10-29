# Observed change in SPTM 27.2 GMMU TLBI verification on the retype and unmap paths

Status: static-analysis observation. The security impact is **not established**.
No exploit, proof of concept, or device test is included or claimed.

## 1. Summary

Between SPTM 27.0.1 and 27.2, the page-retype path and the unmap/drain path
change in two ways that relate to GMMU TLB invalidation (TLBI):

1. 27.2 adds a boot-time device-tree block that reads
   `verify-gmmu-tlbis-at-sync`, `gmmu-tlbi-verification-reg`, and
   `gmmu-tlbi-verification-bit`, and stores their parsed values in a shared
   state structure.
2. 27.2 adds a conditional check, gated on a runtime flag, that serializes the
   retype and unmap paths through a Dekker-style gate and checks a verification
   bit before publishing the new page type.

27.0.1 contains the retype and TLBI issue logic but does not contain the
verification block or the gate.

The change is observable in the binaries. Whether it closes, narrows, or leaves
open any window is **unresolved**. This report makes no claim about impact.

## 2. Artifacts

| Label | Filename | Bytes | SHA-256 |
|---|---|---:|---|
| SPTM 27.0.1 | `sptm_27.0.1 (1).bin` | 1,196,064 | `92f1f932d0a5bc8b2c47c2b7764f319f9575a04ccb387cc70c3a4d28a2f196e8` |
| SPTM 27.2 | `sptm_27.2 (1).bin` | 1,212,448 | `6286607ca0b2d24e7c4f7b3cc0e3e7382df508250c2d1226f973289056640359` |
| SPTM 27.2 IM4P | `sptm_27.2 (1).im4p` | 201,945 | `095ac8eb13826be63923338aade9f8093038b5eff6e2d46b37c74e0b7e1a9bf3` |

Device-specific provenance (checked by byte comparison in the workspace):
the supplied `sptm_27.0.1 (1).bin` is byte-identical to
`sptm-27.0.1/24A446__iPhone14,6/Firmware/sptm.t8110.release`, and the supplied
`sptm_27.2 (1).bin` is byte-identical to
`sptm-27.2b3/24B5099f__iPhone14,6/Firmware/sptm.t8110.release`. Both extracted
copies carry the `iPhone14,6` device identifier in their directory names. The
extraction records (tool, version, command line) for those copies are **not
supplied**.

Build identifiers: the 27.2 IPSW is `iPhone14,6_27.2_24B5099f_Restore.ipsw`
(Build ID `24B5099f`). The 27.0.1 build on the test device is `24A446`. The
IPSW filename for 27.0.1 and its extraction record are **not supplied** in this
workspace.

## 3. Functions (Ghidra 12.1.4, REA composed workflow, image base `0xfffffff027004000` for 27.2)

| Role (analyst inference) | 27.0.1 | 27.2 | Evidence |
|---|---|---|---|
| Retype entry (per-page type change, GMMU TLBI issue) | `FUN_fffffff0270e8d9c` | `FUN_fffffff0270e96f8` | Strings `FTE ... should be held exclusive by sptm_retype()` and `Only CPU pages may need a GMMU TLBI on retype` in both |
| UAT bootstrap (device-tree parsing) | `FUN_fffffff0270af4d4` (4040 B) | `FUN_fffffff0270afb68` (4608 B) | 27.2 adds the verification block before the `gfx-shared-region-base` read |
| Unmap / drain (prepare-unmap) | not reviewed | `FUN_fffffff0270ad8f0` | Reads `+0x81` flag and gate; checks verification bit |
| Gate acquire helper | absent | `FUN_fffffff0270b0eb8` | Spins while `struct+0x91` is nonzero, with a deadline, then sets it |

Shared state structure: `DAT_fffffff0270921b8` (27.2). 27.0.1 counters sit at
`+0x80` through `+0x103`; 27.2 counters are shifted by `+0x10`.

## 4. Observations (binary-derived)

O1. **String presence.** `issue-gmmu-tlbis-at-retype` is present in both.
`verify-gmmu-tlbis-at-sync`, `gmmu-tlbi-verification-reg`,
`gmmu-tlbi-verification-bit`, `UAT Dekker lock acquisition timed out`, and
`Failed to verify TLBI` are present in 27.2 and absent from 27.0.1 (raw byte
search).

O2. **Verification block (27.2 `FUN_fffffff0270afb68`).** When
`verify-gmmu-tlbis-at-sync` is set, the routine requires an 8-byte
`gmmu-tlbi-verification-reg` that is nonzero and 8-byte aligned, passes it
through a helper, and stores the result to `struct+0x88`. It then requires a
4-byte `gmmu-tlbi-verification-bit` with value at most 63 and stores it to
`struct+0x90`. It stores the enable flag to `struct+0x81`. Violations call a
logging-and-halt helper.

O3. **Retype path (27.2 `FUN_fffffff0270e96f8`).** After the TLBI issue
(`SysOp_W`), if `struct+0x81` is set, the routine calls the gate helper, sets
its own interest flag, waits on the other side's flag with backoff, and checks
the verification bit. If `struct+0x648` is set and the bit selected by
`struct+0x90` is still set, it halts with `Failed to verify TLBI`. Then it
releases the gate and continues to publish the new page type.

O4. **Retype path (27.0.1 `FUN_fffffff0270e8d9c`).** After the TLBI issue, the
routine updates counters and continues to publish the new page type. It has
no gate, no verification bit read, and no `+0x81` branch.

O5. **Gate helper (27.2 `FUN_fffffff0270b0eb8`).** Spins while the byte at
`struct+0x91` is nonzero, with a deadline; on timeout it halts with
`UAT Dekker gate acquisition timed out`. Otherwise it sets `struct+0x91 = 1`.
It does not wait for TLBI completion.

O6. **Single-shot check.** The 27.2 verification is a one-time read after the
gate is taken. If the bit is still set, the routine halts. It does not loop
until the bit clears.

O7. **Conditional behaviour.** The gate and check run only when `struct+0x81`
is set. That flag is written from the device-tree property
`verify-gmmu-tlbis-at-sync`. If the property is absent or false, the 27.2 retype
path follows the same sequence as 27.0.1.

## 5. Hypotheses (not established)

H1. The verification gate narrows a window between TLBI issue and publication
of the new page type. This is plausible from O3 and O4 but depends on how the
TLBI completes relative to the publish step, which is not measured.

H2. If `verify-gmmu-tlbis-at-sync` is false on shipping devices, the 27.2 path
is equivalent to 27.0.1 for this window. **Answered for the 27.2 IPSW (section 11): the flag is 1.** The runtime device tree on a 27.2 device is still unchecked:
device-tree content on a 27.2 device has not been inspected.

H3. The single-shot check in O6 could leave a window if TLBI completion is
slower than the gate's deadline, or if the bit reflects a different scope than
the page being retyped. **Unverified.** The bit index is global in the code
read so far.

H4. The consumers of `struct+0x81`, `+0x88`, and `+0x90` beyond the three
functions above have not been enumerated. About 100 cross-references point at
the structure; only three functions were read.

## 6. Unknowns and what would resolve them

| Unknown | Needed data |
|---|---|
| Whether the flag is enabled on shipping devices | **Resolved for the 27.2 IPSW device tree, see section 11.** Remaining: runtime device-tree dump from a 27.2 device, and the 27.0.1 IPSW device tree |
| Whether the bit is per-page or global | Hardware register documentation or a vendor statement; static analysis cannot settle it |
| Whether the gate deadline covers TLBI completion | Timing data from hardware; out of scope for static analysis |
| Full consumer set of `struct+0x81/+0x88/+0x90` | Enumerate all ~100 xrefs and decompile each consumer |
| 27.0.1 counterpart of the unmap routine | Decompile 27.0.1 `FUN_fffffff0270ad8f0`'s equivalent |

## 7. Reproduction (static analysis only)

1. Verify inputs: `./lab/verify_inputs.sh` (expect five `OK` lines and exit 0).
2. Open each Mach-O in Ghidra 12.1.4 and confirm the function entries in
   section 3 by their string references.
3. Byte-check the strings in section 4 O1 with `grep -a -c -F "<string>" <file>`.
4. Compare decompiler output of the retype routines. Record the Ghidra version
   and analysis options.

No device, DMA client, or DART handle is required for steps 1–4, and none is
described here.

## 8. Impact

Not established. The observation changes the verification and serialization
logic of the retype path under a runtime flag. No privilege boundary crossing
has been demonstrated, and no exploit is described or implied.

## 9. Disclosure

If this is determined to be a security issue, report through Apple Product
Security, separately from any public repository. The report should include this
document, the hashes in section 2, and the unknowns in section 6. It should not
include exploit code or an operational bypass.

## 10. Verification log

Checks run against the workspace files on the date of this section.

| Check | Result |
|---|---|
| SHA-256 of `sptm_27.0.1 (1).bin` | Matches section 2 |
| SHA-256 of `sptm_27.2 (1).bin` | Matches section 2 |
| SHA-256 of `sptm_27.2 (1).im4p` | Matches section 2 |
| Strings, present in 27.0.1 / 27.2 | `issue-gmmu-tlbis-at-retype` 1/1; `verify-gmmu-tlbis-at-sync` 0/1; `gmmu-tlbi-verification-reg` 0/1; `gmmu-tlbi-verification-bit` 0/1; `UAT Dekker lock acquisition` 0/1; `Failed to verify TLBI` 0/1; `should be held exclusive by sptm_retype` 1/1; `Only CPU pages may need a GMMU TLBI on retype` 1/1; `uat_bootstrap_parse_dt` 1/1 |
| 27.2 function addresses in the procedure list | `0xfffffff0270e96f8`, `0xfffffff0270afb68`, `0xfffffff0270ad8f0`, `0xfffffff0270b0eb8` all present |
| 27.0.1 function identities | `FUN_fffffff0270e8d9c` and `FUN_fffffff0270af4d4` returned by decompiler and dossier queries |
| 27.2 `FUN_fffffff0270afb68` body size | 4608 bytes, from dossier |
| 27.0.1 `FUN_fffffff0270af4d4` body size | 4040 bytes, from dossier |
| Structure offsets (`+0x80`, `+0x81`, `+0x88`, `+0x90`, `+0x91`, `+0x648`) | Read from decompiler output; not independently checked against the struct definition |
| Image base `0xfffffff027004000` | Confirmed for both 27.2 and 27.0.1 (REA `binary_overview`, Ghidra 12.1.4) |
| Device build `24A446` | Read from the connected device via `ideviceinfo -k BuildVersion` |
| Supplied 27.0.1 SPTM vs extracted `24A446__iPhone14,6` copy | Byte-identical (SHA-256 `92f1f932…`) |
| Supplied 27.2 SPTM vs extracted `24B5099f__iPhone14,6` copy | Byte-identical (SHA-256 `6286607c…`) |

Open verification items: the structure definition for the offsets, the
consumers of the new struct fields, and the runtime value on a 27.2 device
(section 6). The image base for 27.0.1 is now confirmed (above).

## 11. Device-tree property values (27.2 IPSW, iPhone14,6)

Source: `Firmware/all_flash/DeviceTree.d49ap.im4p` extracted from
`iPhone14,6_27.2_24B5099f_Restore.ipsw` (member listed in `BuildManifest.plist`
under the iPhone14,6 build identity). The IM4P payload is LZFSE-compressed; it
was decoded with the macOS `compression_tool -decode -a lzfse` and parsed as an
Apple device-tree (nodes of length-prefixed properties).

| Property | Node | Value |
|---|---|---|
| `compatible` | `/` | `iPhone14,6` |
| `verify-gmmu-tlbis-at-sync` | `/device-tree/arm-io/sgx` | u32 `1` (enabled) |
| `gmmu-tlbi-verification-bit` | `/device-tree/arm-io/sgx` | u32 `16` (bit index in range [0, 63]) |
| `gmmu-tlbi-verification-reg` | `/device-tree/arm-io/sgx` | u64 `0x0000000204017038` (8-byte aligned, nonzero) |

Interpretation (binary/data-derived):
- The 27.2 gate-and-check path (section 4, O2–O3) is **enabled** for this
  device tree, so H2 is answered for this IPSW: the flag is not off.
- The check reads bit 16 of the register at `0x0000000204017038`.

Not established:
- Whether the runtime device tree on a 27.2 device matches this IPSW file.
- Whether the 27.0.1 IPSW device tree contains these properties. The 27.0.1
  SPTM does not contain the parsing code, so this does not change O1–O7.
- Whether bit 16 of that register corresponds to the page being retyped, or
  whether the register encodes a per-page or global state (H3 still open).

Verification of this section: `compression_tool` decode and a custom parse of
the decoded device tree, both run in the workspace on the date of this section.
