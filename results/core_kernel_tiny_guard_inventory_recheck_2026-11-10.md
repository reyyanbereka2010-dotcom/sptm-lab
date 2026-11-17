# Core-kernel tiny guard inventory recheck — 2026-11-10

## Scope

This pass reviewed the remaining unmentioned rows from
`lab/kc/kext_delta_scan_kernel.json` after filtering for short A446→B119
function deltas with an added conditional branch. The exact candidate set was
14 rows, all in the core-kernel inventory and all already below the small-
function threshold used for this audit. Existing closed candidates, including
the IPC request-table store, were not rerun.

## Verdict

No new kernel read/write primitive was found. Confidence: **Medium-High** for
the static classification. The rows are internal bookkeeping, callback,
allocator, or fixed-structure state updates. None showed a sandbox-controlled
address/value pair, a user copyout, a pointer disclosure, or an indexed store
whose base and index both derive from app input.

`kread backend: NONE`; `kwrite backend: NONE`; `target proof: CLOSED`.

## Candidate grouping

| A446 → B119 | Static classification | Relevant evidence |
| --- | --- | --- |
| `0xfffffff00a91d720` → `0xfffffff00a9637c4` | allocator/object validation artifact | no direct A-side BL caller; B-side object initialization and fixed-field setup |
| `0xfffffff00a348c80` → `0xfffffff00a3897e0` | VM-pressure/internal state path | callers are internal; stores are stack/object state, not an external destination |
| `0xfffffff00a7fa970` → `0xfffffff00a83e548` | callback/object bookkeeping | no direct caller in the extracted A-side call list; authenticated indirect call and fixed state |
| `0xfffffff00a911800` → `0xfffffff00a9553f8` | fixed object initialization | no direct A-side BL caller; stores use constant object offsets |
| `0xfffffff00aa41e74` → `0xfffffff00aa864c4` | internal callback/object state | no user pointer or indexed external write observed |
| `0xfffffff00a768368` → `0xfffffff00a7ab998` | internal callback | caller `0xfffffff00a28eb74`; no user-facing output or arbitrary destination in the examined body |
| `0xfffffff00aa5b3e4` → `0xfffffff00a9fd38` | global callback loop | caller `0xfffffff00a2297cc`; authenticated callback dispatch, no user-derived address/value |
| `0xfffffff00aa421f0` → `0xfffffff00aa86774` | internal callback | caller `0xfffffff00a4533fc`; fixed internal state |
| `0xfffffff00aa5b1a8` → `0xfffffff00a9fb40` | global table/callback logic | callers `0xfffffff00a23a328` and `0xfffffff00a23aa18`; no external pointer flow |
| `0xfffffff00a6cce88` → `0xfffffff00a710044` | `nd6_rtr.c` route-reference bookkeeping | fixed fields such as `[x19+0x1c0]` and `[x0+0x40]`; no arbitrary address/value |
| `0xfffffff00a549294` → `0xfffffff00a58ac20` | `nat464_translate_46` internal translation state | fixed structure and stack stores; no user copyout or attacker-selected destination |
| `0xfffffff00a3462f8` → `0xfffffff00a386c70` | internal file/network state | fixed-offset object stores; no indexed external write |
| `0xfffffff00a33409c` → `0xfffffff00a374b88` | internal file/network state | fixed-offset object stores; no indexed external write |
| `0xfffffff00a4e0314` → `0xfffffff00a521700` | low-power event callback | no direct caller in the extracted list; stack/event handling only |

Several pairs have weak or absent direct-call evidence and may be scanner
pairing artifacts. The network-related pairs are worth retaining as ordinary
kernel attack-surface inventory, but their observed writes update driver-owned
structures at fixed offsets. A network-reachable path is not, by itself, an
arbitrary kernel write.

## What the new checks mean

The added branches are consistent with bounds or invariant hardening around
internal counters, table state, or callback state. This inventory did not find
an old-build user-controlled index, a new-build removed validation, an
uninitialized pointer, or a new sandbox-reachable IPC/IOKit entry point. It
also did not establish a memory corruption event in A446; the diff alone is
not proof that any invalid state is attacker-reachable.

## Device decision

MiPhone was verified read-only as iPhone14,6/A15 on 24A446 with Developer Mode
enabled and a paired wired connection. No malformed packets, port sprays,
crash pressure, credential changes, or kernel-memory operations were sent.
There is no distinguishing device-side test for these rows until provenance
shows external control of an index, pointer, or object lifetime.

## Remaining useful leads

The existing IPC request-table report remains the only nearby A446 site with a
write-shaped instruction sequence, but its `ie_request` producer is still
kernel-owned and prior MiPhone attempts were negative or inconclusive. The
decmpfs result remains read-side disclosure evidence only; it does not bridge
to kernel R/W. The IOSurface selector-17 result remains a lifecycle hypothesis
until a controlled lifetime trace proves a freed-object dereference.
