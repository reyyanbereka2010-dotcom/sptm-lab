# IOSurface selector-17 and decmpfs audit — 2026-11-09

Target: iPhone SE (3rd generation), `iPhone14,6`, A15/T8110, iOS 27.0.1
`24A446`. Comparison build: iOS 27.2 `24B119`.

## Verdict

The strongest confirmed result is the decmpfs read-side disclosure. IOSurface
selector 17 has a real pre-/post-fix lifetime-ordering defect and is reachable,
but the device evidence establishes only a race window and race pressure—not an
observed use-after-free, controlled replacement, kernel read, or kernel write.

## Confirmed findings

### IOSurface selector 17

The static A/B difference is a lifecycle hardening fix:

| Build | Insertion | Teardown | Ownership implication |
|---|---|---|---|
| 24A446 | Selector 17 can insert a notification node carrying the client pointer at `node+0x58` without checking client teardown state. | Nodes are removed/released, but no client `not-ready` state is set before the list is drained. | The node can outlive the client reference it stores; a concurrent consumer can dereference stale client state. |
| 24B119 | The insertion path reads `client+0xf1` while holding the context lock and rejects the operation when teardown has started. | Teardown sets the same byte before removing/releasing notification nodes, under the same lock. | New inserts are serialized out after teardown begins, and the existing list is drained before client release. |

The patch changes ordering and admission state; it does not show a new explicit
`retain(client)`/`release(client)` pair. Correctness therefore relies on the
context lock plus notification-list ownership and teardown ordering. The
unchanged consumer reads client fields including `+0xd8`; the broader static
trace also shows that value reaching the lock call and stale-list unlink code
writing through node-derived links. That is a genuine write-shaped consequence
if a controlled replacement object were obtained.

The live SE 3 runs confirm reachability of the 24A446 path: selector 17 accepts
the 24-byte asynchronous shape, and bounded churn/storm runs complete without
`kIOReturnNotReady` (the 24B119 guard is absent). They did not show stale-object
consumption, a fault, a replacement object, an integrity change, or device loss.
The type-segregated allocation evidence further prevents treating generic
user-controlled allocations as a replacement for the freed client. The observed
`MACH_SEND_INVALID_DEST` and `MIG_SERVER_DIED` results are IPC teardown artifacts.

**Classification:** confirmed lifecycle-race/UAF candidate and confirmed 24B119
hardening delta; actual UAF execution remains unobserved. Confidence: High for
the patch localization and reachability, Medium for the concrete race becoming
an executed UAF.

### decmpfs 113910

The A446 zlib compressor kext lacks the 24B119 diagnostic/check for a chunk
producing fewer bytes than expected. The B119 disassembly contains the
`produced ... expected bytes` path and a comparison of produced versus expected
totals before returning success; A446 does not contain that string/check path.

The sandboxed helper can set the decmpfs metadata and read the result on the SE
3. Existing captures are reproducible at the behavior level:

| Capture set | Result |
|---|---|
| `chunked-produce0-one`, fresh runs 1–3 | 131,072 bytes each; first 64-KiB region had 229/341/16,431 nonzero bytes; second 64-KiB region was all zero in every run. |
| `chunked-valid`, eight controls | 131,072 bytes and identical content across all runs, matching the generated original. |
| Fresh pull/scoring | 3/3 pulls succeeded; zero offsets had the same nonzero qword in at least two runs. |

This establishes an app-visible disclosure of bytes not supplied by the
zero-output chunk, consistent with an unwritten kernel-side decompression slot.
It does not establish that any particular byte is a kernel pointer. The
pointer-shaped values are heuristic classifications; they move across offsets
and runs, and the fresh set has no stable nonzero qword. The static evidence
supports a read-only missing-validation bug, not a write sink.

**Classification:** confirmed reproducible information disclosure, read-only;
unstable and not a verified KASLR or kernel-pointer leak. Confidence: High for
the disclosure behavior and patch delta, Low for any address interpretation.

## Unresolved hypotheses

- IOSurface: an asynchronous consumer may dereference a freed client on the
  24A446 window, but no run proves that the consumer executed after the client
  was freed. Controlled same-type reuse and a deterministic stale-node effect
  remain absent.
- decmpfs: the exact provenance of each disclosed byte (allocator residue,
  initialized sentinel/poison, or another kernel-side buffer state) is not
  individually attributed. A stable kernel address, KASLR slide, `ucred`
  pointer, or heap grooming result is unproven.

## Unsupported exploit claims

The reviewed evidence does **not** support claims of kernel R/W, uid 0, an
arbitrary kernel destination/value, a verified kernel pointer leak, a completed
IOSurface UAF, or a decmpfs-to-write pairing. No new crash-pressure or selector
sweep was performed for this audit.

Primary evidence: `results/iosurface_sel17_uaf_closure_2026-11-09.md`,
`results/iosurface_uaf_recheck_2026-11-08.md`,
`results/decmpfs_current_recheck_2026-11-09.md`,
`results/decmpfs_disposition_2026-11-05.md`, and `STATUS.md` §§165–167,
198, 201, 211, 215, 219–220.
