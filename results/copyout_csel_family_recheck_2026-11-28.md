/**
 * [INPUT]: depends on the hash-pinned 24A446 and 24B156 decompressed kernelcaches; depends on va_disasm.py and the copyout residual ledger
 * [OUTPUT]: provides a paired csel-family classification for source initialization, selected length, destination provenance, and caller reachability
 * [POS]: host-only evidence receipt for the G5 copyout residual audit; it does not construct an exploit or claim kernel R/W from an unresolved path
 */

# Copyout `csel` family recheck

Host-only, hash-pinned A446/B156 review of all 19 paired residual rows whose
copy length is formed by a `csel` instruction. The review separates source
initialization from destination provenance and application reachability.

## Pinned inputs and checks

- 24A446 kernel SHA-256: `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71`
- 24B156 kernel SHA-256: `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4`
- Source ledger: `results/copyout_residual_rows_2026-11-27.json`
- Disassembler: `lab/kc/va_disasm.py`
- Tool check: required iOS tooling passed; `class-dump` is absent and not required
- Input verification: passed
- Device activity: none

## Classification

| # | A446 copyout | B156 copyout | Selected length | Source/path result | Verdict |
|---:|---|---|---|---|---|
| 1 | `0xfffffff00a3de94c` | `0xfffffff00a41f760` | `[0, 0x10]` | Dominating 16-byte initialization | Scoped clean negative |
| 2 | `0xfffffff00a52f210` | `0xfffffff00a570aa4` | `[0, 0x74]` | Unconditional prologue zeroes the complete source; helper writes are redundant | Scoped clean negative |
| 3 | `0xfffffff00a5ec2b4` | `0xfffffff00a62ef8c` | `[0, 4]` | Entry zero dominates recovered paths; stable `sp+0xc` source | Scoped clean negative |
| 4 | `0xfffffff00a5ef9c8` | `0xfffffff00a6326a0` | `[0, 4]` | Entry and path stores initialize stable `sp+0xc` source | Scoped clean negative |
| 5 | `0xfffffff00a630f88` | `0xfffffff00a673c3c` | `[0, 4]` | Entry and path stores initialize stable `sp+0xc` source | Scoped clean negative |
| 6 | `0xfffffff00a652f74` | `0xfffffff00a695d18` | `[0, 0x1a8]` | Complete bounded source initialization in the examined path | Scoped clean negative |
| 7 | `0xfffffff00a654624` | `0xfffffff00a6973c8` | `[0, 4]` | Entry and row-specific stores initialize stable `sp+0x40` source | Scoped clean negative |
| 8 | `0xfffffff00a695970` | `0xfffffff00a6d845c` | `[0, 0x10]` | Complete bounded source initialization | Scoped clean negative |
| 9 | `0xfffffff00a695f94` | `0xfffffff00a6d8a80` | `[0, 4]` | Reachable dispatch arms store a complete `sp+0x3c` word; apparent bypass is selector-inconsistent | Scoped clean negative |
| 10 | `0xfffffff00a698078` | `0xfffffff00a6dab64` | `[0, 4]` | Complete `sp+0xc` initialization and bounded 4-byte source | Scoped clean negative |
| 11 | `0xfffffff00a6a0868` | `0xfffffff00a6e348c` | `[0, 4]` | Ledger `sp` movement is an early-return epilogue; entry zero dominates stable `sp+0x1c` source | Scoped clean negative |
| 12 | `0xfffffff00a6fce34` | `0xfffffff00a74046c` | `[0, 0x14]` | Complete bounded source initialization | Scoped clean negative |
| 13 | `0xfffffff00a700aa8` | `0xfffffff00a7440e0` | `{4, 8}` | Complete 8-byte source initialization | Scoped clean negative |
| 14 | `0xfffffff00a7c67d4` | `0xfffffff00a80a2a0` | `[0, 4]` | Complete bounded source initialization | Scoped clean negative |
| 15 | `0xfffffff00a7d7794` | `0xfffffff00a81b2f4` | `[0, 4]` | Complete `sp+0x20` initialization and bounded 4-byte source | Scoped clean negative |
| 16 | `0xfffffff00a7f2900` | `0xfffffff00a8364d8` | `[0, 0x28]` | Complete bounded source initialization | Scoped clean negative |
| 17 | `0xfffffff00a817b3c` | `0xfffffff00a85b734` | `[0, 8]` | Entry zero or successful full-width 8-byte source fill | Scoped clean negative |
| 18 | `0xfffffff00a817bfc` | `0xfffffff00a85b7f4` | `[0, 8]` | Complete bounded source initialization | Scoped clean negative |
| 19 | `0xfffffff00a8349d4` | `0xfffffff00a878804` | `[0, 0x10]` | Complete bounded source initialization | Scoped clean negative |

Totals: **19 scoped clean negatives**, **0 OPEN rows**, and **0 demonstrated
arbitrary kernel R/W primitives**.

For `cmp length, cap; csel copy_length, length, cap, lo`, the conservative
unsigned range is `[0, cap]`. Row 13 selects between fixed values 4 and 8;
it is not a min operation.

## Re-adjudicated row: 0x74 pair

### 24A446

The callsite is `0xfffffff00a52f210`. The source is `sp+0x40`, and the length
is capped at `0x74`. The unconditional prologue stores zero the complete
`[sp+0x40, sp+0xb4)` source interval. The helper call at
`0xfffffff00a52ef90` also writes `sp+0xa4..sp+0xac`, but those bytes are
already covered. The branch at `0xfffffff00a52edf4` can skip the helper without
exposing an uninitialized source range.

### 24B156

The callsite is `0xfffffff00a570aa4`. The source is `sp+0x40`, and the length
is capped at `0x74`. The unconditional prologue stores zero the complete
`[sp+0x40, sp+0xb4)` source interval. The helper call at
`0xfffffff00a570824` also writes `sp+0xa4..sp+0xac`, but those bytes are
already covered. The branch at `0xfffffff00a570688` can skip the helper without
exposing an uninitialized source range.

This is a **scoped clean negative** for source over-read and uninitialized
stack disclosure. The destination is loaded from an object field, and no
ordinary application-facing path or caller-selected arbitrary kernel address
has been proven.

## Re-adjudicated row 7 pair

The paired row at A446 `0xfffffff00a654624` and B156
`0xfffffff00a6973c8` uses `sp+0x40` as its source and selects at most four
bytes. In A446, the containing function's only frame changes are the entry
`stp`/`sub sp, #0x220` sequence. The entry dispatch initializes the source
with either a zero vector pair or `str wzr`, and the row-specific blocks can
replace it with a complete 32-bit value. In B156, the corresponding entry
arms and row-specific stores are structurally identical. Neither build has a
second stack-pointer adjustment before the sink.

The `ldr`/`mov #4`/`cmp`/`csel` sequence bounds the selected length to
`[0, 4]` in both builds. This is a scoped clean negative for source
over-read and uninitialized-stack disclosure. Destination provenance, caller
reachability, and the aggregate residual contract remain OPEN. Receipt:
`results/copyout_csel_004_row7_recheck_2026-11-28.md`.

## Re-adjudicated rows 3–5

The paired rows 3–5 use `sp+0xc` and cap the selected length at four bytes in
both builds. The recovered function-entry CFGs show entry zeroing before the
internal dispatches. Rows 3 and 4 have later stack restoration blocks, but the
copyout paths do not cross those blocks; row 5 has no intra-function indirect
edge before the sink. The frame-relative source coordinate is therefore stable
on the recovered paths, and no source over-read or uninitialized-stack
disclosure is shown.

These are scoped clean negatives for source initialization, frame stability,
and selected length. Destination provenance, external mid-function entry,
caller reachability, and the aggregate residual contract remain OPEN. Receipt:
`results/copyout_csel_rows3_5_recheck_2026-11-28.md`.

## Re-adjudicated row 9 pair

The paired row at A446 `0xfffffff00a695f94` and B156
`0xfffffff00a6d8a80` uses `sp+0x3c` as its source and selects at most four
bytes. In each build, the reachable dispatch arms converge on a complete
32-bit store to that source slot. The only apparent store bypass is guarded
by a repeated selector comparison that is false on every path reaching the
dispatch, so it is dead linear-sweep code rather than a reachable source
hole. No second stack-pointer adjustment occurs before the sink.

This is a scoped clean negative for source over-read and uninitialized-stack
disclosure. Destination provenance, caller reachability, and the aggregate
residual contract remain OPEN. Receipt:
`results/copyout_csel_004_row9_recheck_2026-11-28.md`.

## Re-adjudicated row 11 pair

The paired row at A446 `0xfffffff00a6a0868` and B156
`0xfffffff00a6e348c` uses `sp+0x1c` as its source and selects at most four
bytes. The reported `add sp, sp, #0x200` is an early-return epilogue and is
not on a sink-reaching path. The entry `str wzr` dominates the sink in both
builds, and no indirect branch bypass was recovered before the copyout.

This is a scoped clean negative for source over-read, uninitialized-stack
disclosure, and the stack-coordinate warning. Destination provenance, caller
reachability, and the aggregate residual contract remain separate questions.
Receipt: `results/copyout_csel_004_row11_recheck_2026-11-28.md`.

## Destination and reachability boundary

The review identifies the final `x1` definition for each row. The definitions
are object-derived or register-forwarded. That fact does not prove that the
destination is caller-controlled, that it is an arbitrary kernel address, or
that the containing function is reachable from a sandboxed application.

Several rows have direct internal callers or authenticated/encoded table
references. No row has a complete proof from a syscall, external method, or
sandbox-reachable user client to an arbitrary kernel destination.

## Final verdict

The csel family contains nineteen scoped source/length negatives and no
unresolved source-coordinate paths. The 0x74 pair is clean because the
unconditional prologue zero-fill dominates the sink even when the helper is
skipped. The family does not demonstrate arbitrary `kread`, arbitrary
`kwrite`, or a complete application-reachable kernel R/W chain.

