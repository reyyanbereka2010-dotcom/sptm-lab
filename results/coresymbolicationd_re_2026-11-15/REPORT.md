# coresymbolicationd — delivered root-parser RE + on-device reachability (2026-11-15)

Target: iPhone14,6 (A15/t8110), iOS 27.0.1 / build 24A446.
Daemon: `/System/Library/PrivateFrameworks/CoreSymbolication.framework/coresymbolicationd`
(uid 0), Mach service `com.apple.coresymbolicationd`.

This closes the **coresymbolicationd branch of grey-area G4**. Prior work
(`results/coresymbolicationd_xpc_2026-11-08.txt`) had only a black-box sketch
("dispatches cmd 1–10, framing TBD"). The blocker then was that the binary was
not extracted and the `cmd` key names were unknown. Both are now resolved.

## 1. Binary acquisition (unblocks the RE)

The daemon lives on the root filesystem DMG `043-70487-663.dmg.aea` (7.98 GB
AEA) inside `vuln-27.0.1.ipsw`. `ipsw` (v3.1.739) mounts it directly:

```
ipsw extract --files --pattern '.*coresymbolicationd.*' vuln-27.0.1.ipsw -o <out>
```

27 s, no manual AEA key needed. Extracted:
- `.../CoreSymbolication.framework/coresymbolicationd` — 150 480 B, arm64e,
  `__TEXT` @ `0x100000000`, `PROJECT:CoreSymbolication-64578.82.1`.
- `.../LaunchDaemons/com.apple.coresymbolicationd.plist` — MachService, on-demand.

Full disassembly: `../csym_fs_extract_2026-11-15/coresymbolicationd.dis`, `llvm-objdump`.

## 2. Exact protocol (from the peer event handler @ 0x100000e54)

`coresymbolicationd_peer_event_handler` dispatches on
`xpc_dictionary_get_uint64(msg, "cmd")`:

| cmd | input key(s) | semantics | reply |
|----:|---|---|---|
| 0,1 | — | default | empty dict |
| 2 | `filters` (array of 9-elem arrays) | `match_archives`; empty filters ⇒ match-all | `results` = array of `[uuid, u64×8]` |
| 3 | `filters` | same, alternate block | `results` |
| 4 | `entry` (9-elem array) | `match_archive` → `is_entry_in_bounds` → box | `shmem`,`major_version`,`minor_version` |
| 5 | `archive_shmem` (xpc shmem) **or** `archive` (bytes) + `entry` | `add_archive` (upload a TMMapArchive) | `write_errno`,`shmem`,`results`,versions |
| 6 | — | `status` | `capacity`,`count`,`bytes_total`,`uptime`,`version`,`free_capacity` |
| 7 | — | `validate` | `is_valid` |
| 8 | — | **root-only** (`cbnz euid` ⇒ no-op for uid≠0): async compact | — |
| 9 | `free_capacity` (u64) | purge/trim | `success` |
| 10 | `entry` | read/metadata block | — |

Key strings (from `__cstring`) confirm the grammar: `cmd entry filters archive
archive_shmem shmem metadata results count capacity bytes_total free_capacity
is_valid success version symbol_count source_info_count text_length region_count
has_dsym major_version minor_version cpu_type cpu_subtype`.

### ArchiveEntry layout (`MMapArchiveFileSystem::ArchiveEntry(XPCArray,uid)` @ 0x1000044e8)

0x38 bytes; element[0..8]: `uuid`, `size`(u64, 16 K-aligned), `u64`, `uid`(u32),
`u32`(16 K-aligned), `u32`, `u16`, `u16`, `bool`. `validate()` @ 0x100003120
requires: non-null UUID, `+0x18≠0`, `+0x20≠0xffffffff`, `+0x10≠0 && (＋0x10&0x3fff)==0`,
`+0x24≠0 && (+0x24&0x3fff)==0`.

**uid scoping is enforced.** The ctor takes the connection euid; a normalized
`csinv` maps euid 0 → `-1` (trust the client's element[3]) and any non-zero
euid → force element[3]=euid. `matches()` @ 0x100003374 additionally compares
`+0x20` (uid) and the version fields, so a uid-501 client can only match/box its
own entries. This explains the observed `field[3]==501` on every `cmd=2` record.

## 3. On-device reachability — CONFIRMED from uid 501

Transport: repo SSH helper, `xpcsend <svc> k=v ...` (values: bare number→u64,
`mix:`/`nested:`/`uuid:`/`data:` arrays/blobs).

- `cmd=2` (first call) → `results` array of **181** records `[uuid, u64×8]`;
  a second call returns `count=0` (draining/consume-once view).
- `cmd=6` → `capacity=256, count=21, bytes_total=12025856, uptime≈16248, version=1`.
- `cmd=7` → `is_valid=2`; `cmd=9` → `success=1`.

**Write is reachable.** With a *valid* minimal TMMapArchive (0x60 B: `[0x04]=0x60`,
checksum `[0x30]=Σwords(0x00..0x2c)=0x60`) plus a 9-field `entry`:

```
xpcsend com.apple.coresymbolicationd cmd=5 archive=data:<blob> entry=mix:uuid:AABB…,u64:16384,…
→ { write_errno = 0; shmem = 16384 bytes; results = [AABBCCDD-…, 295501824, 16384, 501, 16384, …];
    major_version = 0; minor_version = 0 }
```

The daemon **stored our archive** (`cmd=6` count 21→22), and `cmd=4` with the
same entry boxed it back as a 16384-byte `shmem` (a mapping of daemon storage).
So a uid-501 process can inject into, and read back from, the root daemon's
mmap archive store.

## 4. Memory-safety assessment (negative)

Validation applied to the uploaded blob, in order:

1. Handler size chain @ 0x10001824–0x100018d4 — **64-bit** (`umaddl`) accumulation
   of every count field against `[archive+4]` and the mapped length; failure ⇒
   `write_errno=6`.
2. `add_archive` @ 0x100003850 — UUID non-null, uid≠−1, `len≥0x60`, `len≥[+4]≠0`,
   `[+0x18]≠0`.
3. `TMMapArchive::calculate_checksum` @ 0x100003fa0 — `[+0x30]` must equal
   Σ of the 12 header words.
4. `TMMapArchive::are_offsets_in_bounds` @ 0x100003d34 — walks the internal
   tables. Its arithmetic uses 32-bit `w` multiplies (a *prima facie* overflow),
   **but the step-1 64-bit chain bounds every count to ≤ `[+4]` ≤ mapped length
   before it runs**, so the overflow is unreachable.
5. `matches()`/`is_duplicate_entry`/`is_replacement_entry` — `memcmp` of the
   stored vs new archive, len-bounded.
6. `_xpc_dict_box_entry` @ 0x100002298 — ms the *stored* entry (match_archive
   copies the stored 0x38-byte entry over the caller's entry at 0x1000021f0),
   then `is_entry_in_bounds` (fstat: `size+[+0x24] ≤ filesize`) bounds the mmap.

Type safety: all XPC reads go through typed `XPCDictionary::get_object(key,type)`
and `XPCArray::get_uuid/get_uint64(idx)` accessors that reject wrong types, so
the classic `xpc_dictionary_get_value` type-confusion class does not apply.

### Crash-oracle sweep (bounded, 7 malformed `cmd=5` blobs)

| case | shape | result |
|---|---|---|
| A | truncated 0x40 | `write_errno=6` |
| B | `[+4]=0xffffffff` | `write_errno=6` |
| C | `[+8]=0xffffffff` | `write_errno=6` |
| D | `[+0x2c]=0xffffffff`, valid checksum | empty reply, no fault |
| E | 0x60 × 0xff | `write_errno=6` |
| F | `[+0x58]=4`, valid checksum | `write_errno=6` (handler caps `[+0x58]`) |
| G | `[+0x58]=0x60`, valid checksum | `write_errno=6` |

Daemon **uptime unchanged (16972 s)** across the sweep and `id` still uid 501 —
no crash, no respawn, no state change. F/G are the important ones: the step-1
chain requires `0x60+[+0x58] ≤ [+4] ≤ len`, so the `are_offsets_in_bounds` table
walk can never leave the blob.

## 5. Verdict

The coresymbolicationd surface is **reachable from uid 501** (a real, previously
unproven fact: the daemon accepts and persists client archives) but **uniformly
validated** (checksum + 64-bit size-chain + bounds + typed accessors + uid
scoping + stored-entry overwrite). No memory-corruption, type-confusion, OOB, or
uid/ownership logic bug was found that yields a privilege transition.

**No uid 0, no kernel read/write.** This branch of G4 is **CLOSED**.

Residual limits (honest): the audit covered the parser + ingest/box/dedup paths
by hand; it was not an exhaustive symbolic fuzz, and the root-only compact path
(`cmd=8`, `copy_locked`, `punch_cache_hole`) is unreachable from uid 501 and was
not driven on-device.

## Artifacts

All under `results/csym_fs_extract_2026-11-15/`:

- `24A446__iPhone14,6/System/Library/PrivateFrameworks/CoreSymbolication.framework/coresymbolicationd` — extracted binary (arm64e).
- `coresymbolicationd.dis` — full `llvm-objdump` disassembly.
- `24A446__iPhone14,6/System/Library/LaunchDaemons/com.apple.coresymbolicationd.plist` — launchd job.
- `extract.log` — extraction transcript.
