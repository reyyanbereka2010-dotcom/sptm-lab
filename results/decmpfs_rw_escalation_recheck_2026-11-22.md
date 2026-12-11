# decmpfs read-to-R/W escalation recheck — A446 versus B119

Date: 2026-11-22

Scope: recheck whether the already-observed A446 decmpfs bounded disclosure
can be escalated into an arbitrary kernel read or write by following the
corresponding A446-to-B119 AppleFSCompressionTypeZlib change.

## Result

The decmpfs behavior remains a real, bounded read-side disclosure. The
analyzed changed decode path contains no direct arbitrary `kread` or `kwrite`
sink: it has no `copyout` destination, no user-selected destination pointer,
and no store of an attacker-selected value through an attacker-selected
address.

This is a clean negative for a direct arbitrary R/W sink in the analyzed
changed path. The standalone kext alone leaves the outer ABI provenance of
`x3` incomplete, but the embedded full kernelcaches resolve that provenance
for the 24A446 and 24B119 call topology. The broader disclosure remains a
positive read-side result and is not promoted to arbitrary R/W.

## A446-to-B119 routine comparison

The most relevant changed routine is function 13 in the standalone kext:

| image | routine | size | observation |
|---|---:|---:|---|
| 24A446 | `0xfffffff0088ca0cc` | `0x4b0` | no corresponding coverage/zero-fill block |
| 24B119 | `0xfffffff0088f7520` | `0x4fc` | adds bounded coverage validation and zero-fill |

The B119 routine walks the chunk-coverage bytes, accumulates the produced
coverage, tracks the highest observed chunk index, rejects coverage above the
bounded expected maximum, and zero-fills the bounded internal output region
before the later decode path. In pseudocode, the added control flow is:

```text
coverage = sum((0x14 - byte) << shift)
highest_chunk = max(highest_chunk, byte)
if coverage > 0x100000:
    return error
zero_fill(context, 0, 1 << highest_chunk)
```

The exact helper call target is an internal zero-fill/memset-like routine.
The added code is consistent with hardening against stale or under-produced
decode output. It does not itself select an arbitrary kernel address.

## Sink and provenance review

The changed routine loads `x19` from incoming `x3`, uses `x20` as the input
byte source, and writes bounded fields through the `x19` context plus stack
locals. The disassembly shows no `copyout` call and no user-range destination
derived from the hostile input.

One observed B119 call site at `0xfffffff0088f9980` passes a context in `x0`
and stack-built metadata in `x1`:

```asm
add x1, sp, #0xa0
mov x0, x19
bl  0xfffffff0088f7760
```

The standalone kext does not identify every caller by symbol name. The full
24A446 and 24B119 kernelcaches nevertheless resolve the relevant call graph.
Each image has seven direct calls to this helper. The dispatcher has two
direct callers in each image. In A446, the dispatcher receives `x4` from
`[x21+0x38]`. In B119, it receives `x4` from an internal pointer saved at
`[sp+0xd0]`; that pointer is produced by the kext's internal allocation path.

The helper's direct callers pass either a stack-local workspace or a pointer
derived from that internal state. The full-image scan shows no user-range
pointer or attacker-selected address reaching the helper's `x3` context
argument. This closes the caller-provenance branch as a clean bounded
negative for the analyzed 24A446/24B119 topology. It does not claim a result
for a different unreviewed build or an unseen runtime-loaded replacement.

## Device evidence

The independent A446 decmpfs run using `chunked-produce0-one` returned actual
131072-byte buffers. Repeated buffers contained moving kernel-shaped residue,
but no stable pointer or stable address-selected value. The existing classifier
therefore reports `UNSTABLE-DISCLOSURE`, not a stable arbitrary read.

No chosen kernel address was read. No chosen kernel value was written. No
credential mutation or UID transition was observed. MiPhone was unavailable
for this pass, so no new device-side escalation claim is made.

## Classification

| lead | status | boundary |
|---|---|---|
| A446 missing under-production initialization | CLEAN POSITIVE | bounded disclosure |
| direct arbitrary R/W in the analyzed changed decode path | CLEAN NEGATIVE | no direct arbitrary sink found |
| outer `x3` caller provenance | CLEAN NEGATIVE | full A446/B119 topology resolves to stack/internal state |
| stable pointer/address-selected read | NOT OBSERVED | moving residue only |
| kernel write, credential change, or UID change | NOT OBSERVED | no device evidence |

Receipts:

- `results/g14_decmpfs_read_positive_2026-11-21.md`
- `results/g14_decmpfs_groom_ports_2026-11-22/verdict.json`
- `results/g14_decmpfs_krwprep_2026-11-22/verdict.json`
- `/path/to/sptm-resources/lab/kc/kernel-24A446.decompressed`
- `/path/to/sptm-resources/lab/kc/kernel-24B119.decompressed`
- `/path/to/sptm-resources/lab/decmpfs_kext/A446/com.apple.AppleFSCompression.AppleFSCompressionTypeZlib`
- `/path/to/sptm-resources/lab/decmpfs_kext/B119/com.apple.AppleFSCompression.AppleFSCompressionTypeZlib`

