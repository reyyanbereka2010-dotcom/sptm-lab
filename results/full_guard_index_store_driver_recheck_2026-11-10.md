# Full guard/index-store driver recheck — 2026-11-10

## Verdict

The fresh guard-to-indexed-store scan produced 31 signatures. After exact
function-boundary and register-provenance review, these collapse to 11 unique
kext-side candidates plus already-known core-kernel bitmap/internal cases.
None supplies a verified kernel read or write primitive, and no MiPhone run is
justified by the current evidence because no candidate has both a concrete
sandbox-openable interface and a safe distinguishing input.

The strongest surviving small lead is the already-documented APFS
purgeable-file handling candidate. This pass independently revalidated it; it
does not constitute a new finding. In two A446 functions,
a nonzero internal byte value reaches an object-owned indexed table. B119 adds
an unsigned range gate that narrows the accepted index to the table's observed
valid range before both the indexed loads and the later read-modify-write. This
is consistent with an old-build internal OOB-index hardening change, but there
is no evidence yet that a sandboxed process controls the byte, the object
layout, or the resulting destination. It remains a static memory-safety
candidate, not confirmed memory corruption or KRW.

## Method and false-positive control

Inputs were `lab/kc/kext_delta_scan.json` and
`lab/kc/kext_delta_scan_kernel.json`, scanned with
`lab/kc/guard_store_scan.py` at `--min-ratio 0.3`. The scanner reports every
indexed store near an inserted guard, so its output was treated as a candidate
generator only. Each candidate was then checked against LC_FUNCTION_STARTS,
full A446/B119 disassembly, and the register definitions reaching the sink.
Repeated guard sites in one function were counted once.

The apparent core-kernel pair around A446 `0xfffffff00a343b9c` was again a
pairing artifact: its exact B119 counterpart is `0xfffffff00a384754` and the
mnemonic sequences match. B119 `0xfffffff00a384634` belongs to a neighboring
function. The previously classified kernel bitmap/internal candidates remain
closed.

## Ranked candidate table

The APFS rows below are a recheck of the existing §147 candidate, not a new
candidate. They are included because the fresh scanner was required to verify
that its indexed-store signatures were not pairing artifacts.

| Rank | Component and function pair | Exact change | Destination/value provenance | Assessment |
|---:|---|---|---|---|
| 1 | APFS purgeable-file path: A `0xfffffff009ff25bc` → B `0xfffffff00a02e7e0` | B adds `ldr w9,[sp,#0x58]`, `cmn w9,#0xc`, `b.lo` before `str x9,[x10,x26,lsl#3]`; a corresponding gate also precedes the indexed loads | `x10 = x19 + 0x48`, an APFS object-owned table; `x26` comes from an internal masked byte/helper result | Reconfirmed existing §147 OOB-index hardening candidate. Old A446 accepts nonzero values more broadly; no trigger or corruption evidence |
| 2 | APFS offline-purge path: A `0xfffffff009ff2c2c` → B `0xfffffff00a02ee64` | B changes the prior `cbz`-only check into `sub`/`cmn`/`b.lo` range validation before the indexed table access and update | `x11 = x20 + 0x48`, internal APFS state; index is `w8` from an APFS record byte | Same old-build internal-index risk class; no arbitrary address or user pointer |
| 3 | APFS `spaceman_resize`: A `0xfffffff00a109a28` → B `0xfffffff00a146750` | B retains/adds `subs`/`b.ls` and `cmp`/`b.hi` checks before updating one of the internal extent fields at `[x11,x9]` | `x11` is a stack-saved/internal APFS object; `x9` is selected from fixed `0x2f0/0x300` fields | Bounds-hardening/structural arithmetic change; not a user-controlled sink |
| 4 | DiskImages UDIF parser: A `0xfffffff0099e9c8c` → B `0xfffffff00a26a4c` | B adds length/termination guards around indexed parser-buffer operations | Input/output pointers are parser-owned buffers; loop offset is compared with the derived bound | Parser hardening; privileged/indirect reachability unresolved; no KRW shape |
| 5 | AppleFSCompressionTypeZlib: A `0xfffffff0088c6e88` → B `0xfffffff0088f4248` | Added checks surround byte/word table dispatch and bounded copy loops | PAC-authenticated internal callback table and internal buffers; offsets are loop-bounded | Internal decompressor hardening; no external destination |
| 6 | ASIOKit: A `0xfffffff0082305cc` → B `0xfffffff00823c8b8` | Added null/state guards around indexed zeroing | Indexed store targets stack-local arrays; inputs are internal helper results | Not a primitive |
| 7 | AppleAVE2: A `0xfffffff0084f48cc` → B `0xfffffff008520bbc` | Added state/bit guards around graph/bitset updates | Stack-local graph/bitset storage; index is bounded by an internal count (`<= 0x3f`) | Overlaps the existing AVE review; no arbitrary kernel destination |
| 8 | ApplePPMCPMS: A `0xfffffff008fe1bec` → B `0xfffffff00901a20c` | Added state and index guards | Stores land in stack-local policy arrays; source is an internal policy record | Not a primitive |
| 9 | ApplePhoneBTM: A `0xfffffff009084e84` → B `0xfffffff0090bdce4` | Guarded table writes and authenticated callback path remain semantically equivalent | Internal BTM tables/objects; table indices derive from validated internal state | No new memory-safety sink |
| 10 | AppleT8110CLPC: A `0xfffffff009370ba8` → B `0xfffffff0093aa7c0` | Added state guard around global bookkeeping update | Global CLPC table; index derives from internal bitmask selection | Hardware/driver state, not app-controlled |
| 11 | AppleT8110CLPC: A `0xfffffff009375100` → B `0xfffffff0093aee90` | Added state guard around scalar/table handling | Internal CLPC state and global tables | No user pointer or KRW path |

## Reachability and MiPhone decision

The APFS functions are present on the SE 3's A15 kernel image, but static
presence does not show that a uid-501 app can select the relevant purgeable-file
record byte or force an invalid object-table state. The other candidates are
filesystem-image, decompressor, media, power-management, Bluetooth, and CLPC
internal paths. No tested IOKit class or selector connects them to an
app-controlled request in the current evidence.

Therefore no device-side pressure, malformed filesystem image, or crash test
was run. A useful next device test would require first identifying a normal
file-API sequence that enters the APFS purgeable-file helper and an output-only
oracle that distinguishes the B119 range gate without corrupting memory.

## Next static inspection targets

1. Resolve callers of the APFS functions containing the purgeable-file strings
   `_collect_purgeable_files_cb`, `_remove_offline_purgeable_file`, and
   `should_purge_file`.
2. Recover the APFS record layouts at offsets `0x20`, `0x30`, `0x48`, `0x58`,
   and `0xc0`, and identify the helper returning the masked index byte.
3. Confirm whether those helpers can consume uid-501-controlled file metadata
   or only kernel-generated purgeability state.
4. For DiskImages, resolve the service/daemon boundary before considering any
   benign parser-reachability test.

## KRW status

No candidate demonstrates an arbitrary kernel address as a load/store base, a
copyout/copyin controlled by the app, a leaked verified kernel pointer, or a
credential-changing effect. `kread backend: NONE`; `kwrite backend: NONE`.
