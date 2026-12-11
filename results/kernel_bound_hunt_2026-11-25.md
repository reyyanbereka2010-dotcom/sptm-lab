# Indexed-store / bounds sweep — iOS 27.0.1 (24A446) → 27.2 (24B119)

Date: 2026-11-25 · Targets: `lab/kc/kernel-24A446.decompressed` (A, target) and
`lab/kc/kernel-24B119.decompressed` (B, fixed reference).

Finishes the sweep whose artefacts were produced earlier but never analysed
(`results/kext_idxstore_delta_2026-11-25.{json,txt}`: 6 paired-changed hits + 22
new-in-B functions; `results/kernel_bound_const_2026-11-25.json`: 4 const-only
rows; `results/kext_delta_scan_a446_b119_2026-11-25.json`: 334 added-bound rows).
Method follows the lab skill: mask **registers and immediates** before counting a
delta as code; reject tens-of-thousands-instruction "functions" as mis-parsed
boundaries; disassemble every promoted candidate on **both** builds myself;
distinguish *the check differs* from *the missing check is exploitable* from
*reachable from an app*; `cannot-determine` is a real verdict.

---

## 0. Bottom line

| Rank | Site | Class | Verdict |
|---|---|---|---|
| 1 | `com.apple.filesystems.apfs` `_remove_offline_purgeable_file` — A `0xfffffff009ff3164` `str x10,[x11,x8,lsl#3]` → B `0xfffffff00a02f3ac` | kernel OOB **write** (heap), index byte `!=0` in A vs `[1,12]` in B | **real pre-fix missing upper bound**; index byte is record/struct-derived; **cannot-determine** for a uid-501 primitive (gate = crafted APFS purgeable metadata ⇒ mount, root/entitled) |
| 2 | `com.apple.filesystems.apfs` `_collect_purgeable_files_cb` — A `0xfffffff009ff2af8` `str x9,[x10,x26,lsl#3]` (+ loads `0x9ff284c`/`0x9ff2850`) → B `0xfffffff00a02ed30` (guard `0xfffffff00a02ea60`) | same bug, sibling callback | **real pre-fix missing upper bound** (write + read); same reachability gate → **cannot-determine** |

Everything else in the three artefacts is churn, a loop-counter store, a
fixed-count zero-fill, or a mis-pair — itemised in §2 so nobody re-runs it.

---

## 1. The finding, verified on both builds

Both sites are the same defect duplicated in the APFS purgeable-space machinery:
an **8-byte counter array at `ctx + 0x48`, indexed by a byte "class" (0…255)**,
where A guards the index only with `!= 0` and B replaces that with a range test
accepting **`1 … 12`** (`sub w,#0xd ; cmn w,#0xc ; b.lo`, i.e. `(unsigned)(x-1) < 12`).
The access is a read-modify-write, so the A side is an OOB **write** of up to
`(255-12)*8 = 1944` bytes past the array (minimum overshoot 8 bytes for `class=13`).

### 1.1 `_remove_offline_purgeable_file` (rank 1) — cleanest instance

Guard, A `0xfffffff009ff314c`:
```
0x9ff314c:  ldrb     w8, [x21, #0x30]   ; w8 = class byte, ZERO-EXTENDED 0..255
0x9ff3150:  cbz      w8, #0xfffffff009ff31bc   ; <<< only rejects 0
0x9ff3154:  ldr      x9, [x21, #0x20]   ; x9 = byte count for this file
0x9ff3158:  add      x11, x20, #0x48    ; x11 = &counter_array[0]   (ctx+0x48)
0x9ff315c:  ldr      x10, [x11, x8, lsl #3]
0x9ff3160:  add      x10, x10, x9
0x9ff3164:  str      x10, [x11, x8, lsl #3]   ; <<< OOB WRITE  array[class] += bytes
```
Guard, B `0xfffffff00a02f38c` (the SAME store at B `0xfffffff00a02f3ac`):
```
0xa02f38c:  ldrb     w8, [x21, #0x30]
0xa02f390:  sub      w9, w8, #0xd
0xa02f394:  cmn      w9, #0xc
0xa02f398:  b.lo     #0xfffffff00a02f404   ; <<< now requires class in [1,12]
0xa02f39c:  ldr      x9, [x21, #0x20]
0xa02f3a0:  add      x11, x20, #0x48
0xa02f3a4:  ldr      x10, [x11, x8, lsl #3]
0xa02f3a8:  add      x10, x10, x9
0xa02f3ac:  str      x10, [x11, x8, lsl #3]
```
The diff (`masked`, ratio 0.989) is exactly one `cbz w8` replaced by
`sub/cmn/b.lo`, at both places the byte is used as an index — a strict tightening,
not a regalloc artifact. Name from the referenced string `_remove_offline_purgeable_file`
(A `0xfffffff007b4fcd5`, `strrefs` both builds). Store width **8 bytes**.

### 1.2 `_collect_purgeable_files_cb` (rank 2)

Guard A `0xfffffff009ff2834`:
```
0x9ff2834:  ldr      w10, [sp, #0x5c]        ; w10 = class byte (out-param of 0x9feb404)
0x9ff2838:  and      x26, x10, #0xff
0x9ff283c:  cbz      w26, #0xfffffff009ff285c   ; <<< only rejects 0
0x9ff2840:  ldr      x8,  [x24, #0x10]!
0x9ff2848:  add      x8,  x19, #0x48
0x9ff284c:  ldr      x8,  [x8,  x26, lsl #3]    ; OOB READ  array[class]
0x9ff2850:  ldr      x9,  [x24, x26, lsl #3]    ; OOB READ  other_array[class]
```
and the same class byte, saved at `[sp,#0x40]` (`stp x14,x26,[sp,#0x38]` @
`0x9ff294c`) and reloaded at `0x9ff29e0`, reaches the counter update:
```
0x9ff2ae8:  cbz      w26, #0xfffffff009ff2b1c   ; <<< only rejects 0
0x9ff2aec:  add      x10, x19, #0x48
0x9ff2af0:  ldr      x9,  [x10, x26, lsl #3]
0x9ff2af4:  add      x9,  x9,  x23
0x9ff2af8:  str      x9,  [x10, x26, lsl #3]    ; <<< OOB WRITE  array[class] += x23
```
Guard B (same place) `0xfffffff00a02ea60`, and B re-tests the saved `(class-0xd)`
at the store (`0xa02ed18: ldr w9,[sp,#0x58]; cmn w9,#0xc; b.lo 0xa02ed54`), so B
bounds both the reads and the write to `[1,12]`. Diff ratio 0.941. Name from
`_collect_purgeable_files_cb` (A `0xfffffff007b4fee1`). Store width **8 bytes**.

The byte source is an APFS record/struct field: site 2 reads it directly at
`[struct+0x30]`; site 1 gets it from `0x9feb404`, which writes `(u16)[rec+0x10]`
into the out-param (`0x9feb484: ldrh w8,[x2,#0x10]; str w8,[x5]`). Either way the
value is a **zero-extended byte (`and #0xff` / `ldrb`)** — it cannot be negative,
which is why the *missing* bound is an upper bound, and `class ∈ [13,255]` is
exactly the unsafe range.

**Direction check (skill rule).** The dominated accesses include an `str`, and the
value written is `array[class] + count` — a real store, not a load. Minimum
displacement is one 8-byte slot (`class=13`), so this is a *slot-targeted*
overwrite, not only a wrecking ball.

**What is proven vs not.**
- Proven: A executes `array[class] += bytes` with `class` only checked `!=0`;
  B bounds `class` to `[1,12]`. Array at `ctx+0x48`; 13 valid slots inferred from
  the bound `[1,12]` (not read from a struct table).
- Not proven: that the array really has 13 entries (so that `class=13` is out of
  bounds) — inferred from the added bound only.
- Not proven: that a non-crafted path yields `class>12` (attacker influence).
- Not proven: app reachability (see §3).

---

## 2. Checked and dismissed (do not re-run)

### 2.1 The 6 paired-changed "inserted indexed store" rows — all churn

| kext | B store | resolution (both builds read) |
|---|---|---|
| AppleH11ANEInterface | `strb wzr,[x19,x8]` @`0x89d1998` | **3-iteration fixed-count zero-fill** (`mov w8,#0x4242; mov w9,#3; …subs w9,#1;b.ne`). Struct-growth init; the tool's `guard->store` was the loop backedge. |
| ApplePPMCPMS | `str w8,[x10,x9,lsl#2]` @`0x9031ff0` | **store byte-identical in A** at `0x8ff9420` (masked 7-gram ratio **1.000**); "inserted" is an alignment artifact. |
| AppleT8110CLPC | `str x8,[x9,x22,lsl#3]` @`0x93aaae8` | CLPC perf-counter accumulator; index is a device-loop counter, table is a shared global; no app path. A twin `0x9341d0c` is an `index∈{0,2}` (from `x21>>0x3d & 2`) derived store. |
| IOAudioCodecs | `strh w9,[x8,x19]` @`0x991354c` | **A has the identical store** at `0x98d6b9c` (`strh w9,[x8,x24]`, same `cmp w26,w17;b.hi` guard); pure register-rename drift (x24↔x19). |
| RTBuddy | `str q0,[x9,x8]` @`0x9fa0da8` | **0x400-byte zero-fill** loop (`mov w10,#0x400; …subs x10,#0x10;b.ne`); fixed bound. |
| com.apple.security.sandbox | `str x9,[x22,w8,uxtw#3]` @`0x9fe5d4c` | **store byte-identical in A** at `0x9fa9e50` (ratio **1.000**); counter-indexed init hook (prior report §2.10 — B adds only two log stubs, no bound). |

### 2.2 The 22 new-in-B indexed-store rows

- **FairPlayIOKit** (9 rows, `nB` 531 … 65427): the big ones are the known
  **prologue-free regions** — `_subdivide` cannot split them, so they are
  *mis-parsed boundaries*, not functions; the stores inside are `strb/str x?,[x?,x?]`
  byte-copy loops with fixed stamps. Masked similarity of the B region against A
  at the same `__TEXT_EXEC` offset is 0.03–0.37 (different code, no A twin).
- **ASIOKit `0x823b880`** (nB 132): the **same function exists in A** at
  `0x822f690`, and A already carries the destination bound
  `add x8,x8,#4; cmp x8,x19; b.hi …` (B `0xa8+…w26 <= size`). Store guarded in both.
- **corecrypto** (4 fns, nB 23–52): fixed-size transform loops
  (`mov w9,#0x100; …subs x9,x9,#1;b.ne`) — loop-counter index, fixed trip count.
- **AppleH11ANEInterface `0x8a769bc`** (nB 170): `mov w10,#0x1f; strb wzr,[x19,x9]; add x9,#1; subs w10,#1;b.ne` — a 31-byte zero-fill.
- **RTBuddy `0x9fa1008`** (nB 72): 0x400-byte zero-fill loop.
- **apfs `0xa11b110`** (nB 520), **ASIOKit `0x824174c`/`0x8285c70`**: app-machinery /
  power code with `sxtw`+`movk #0x2bad` compiler bounds-check idioms present.

The one bound that survives this lens anywhere in the kext set is the apfs pair in §1.

### 2.3 Core-kernel const-only rows (4) — not a tightening

`pktap` record growth (`0x1028→0x11c8`, bound moved with the size param);
`nx_netif_flow_add` / `nx_netif_flow_remove` (`1088→1096`, **struct size 0x440→0x448**,
flowstats grew 8 bytes); one row is a comparison **removed** in B (cannot be a 27.2 fix).

### 2.4 `kext_delta_scan` added-bound rows

334 rows carry `added_ub`; only **77** pass the tool's own ratio/size filter
(`ratio≥0.6`, `0.34≤nA/nB≤3.0`); the other 257 have absurd ratios
(e.g. ANE `nA=137 nB=54 ratio=0.063` with 24 `b.hi` "inserts") — crude whole-function
hash pairing mis-pairs, not code changes. Re-running the guard→indexed-store lens
over the 77 gives exactly: apfs ×2 (real, §1), ANE `0x896be64` (mis-pair; B's
`b.hs` is a normal `idx < count` loop bound), AppleMesaSEPDriver (the `b.hs`
guards a value `csel`, the following `strb` is unrelated). No other site.

---

## 3. Reachability

Both functions live in `com.apple.filesystems.apfs` and are callbacks of the
**purgeable-space reclamation** machinery (`should_purge_file`, the purgeable
directory, `_collect_purgeable_files_cb` / `_remove_offline_purgeable_file`).
The index is a **byte class** taken from an APFS purgeable record / inode field
(`rec+0x10` masked to 8 bits; `struct+0x30` directly).

- Plain uid-501 app: no. There is no syscall/ioctl/fd by which an app supplies a
  purgeable-record "class" byte of 13…255. Apps can request *their own* file be
  purgeable, but the record is written by the filesystem with a legitimate class.
- Crafting the field to `>12` requires **writing/planting APFS metadata**, i.e.
  mounting a crafted APFS volume — on iOS `mount` is a **root / entitlement** path.
  So the direct gate is closed for the app threat model.
- `cannot-determine`: whether some *in-kernel* producer can nonetheless generate a
  class byte `>12` (e.g. a corrupted-but-in-use volume after a fault), which would
  turn this into a DoS/corruption from an already-booted device. Not established.

This is a **real pre-fix missing bound**, but I will not call it an app-reachable
primitive: attacker influence of the index and the userland gate are both unproven.

---

## 4. Negative-result discipline

- Every count was re-derived in this session from the saved JSONs, not inherited:
  6 hits, 22 new-in-B, 334/77 added-bound rows, 4 const rows.
- Register **and** immediate masking was applied before comparing (churn test),
  and each surviving candidate was read on both builds by hand.
- The tool's own "inserted store" claims were cross-checked by locating the store
  in A: three of the six paired hits are byte-identical in A (ratio 1.000) and one
  differs only by register name — i.e. the tool over-reports; the apfs bound was
  confirmed by reading the guard and its dominated store on both builds.
- Absurd function lengths (`nB` up to 65427) were rejected as mis-parsed
  boundaries, not ranked.
- Direction was checked: the dominated access includes an `str`, so this is an OOB
  **write**, not the OOB-read shape that mis-labelled the decmpfs row.

## 5. Unverified / open

- array length at `ctx+0x48` (inferred 13 from the added bound, not read).
- whether class `>12` is reachable without crafting APFS metadata.
- the huge FairPlayIOKit regions were not read instruction-by-instruction (rejected
  as mis-parsed boundaries); a real function could hide inside one.
- no device session was attempted (not needed for a static bounds verdict).

## 6. Reproduction

```
# the two apfs sites, both builds
~/pwnenv/bin/python lab/kc/dis_va.py lab/kc/kernel-24A446.decompressed 0xfffffff009ff314c 12
~/pwnenv/bin/python lab/kc/dis_va.py lab/kc/kernel-24B119.decompressed 0xfffffff00a02f38c 14
~/pwnenv/bin/python lab/kc/dis_va.py lab/kc/kernel-24A446.decompressed 0xfffffff009ff2834 12
~/pwnenv/bin/python lab/kc/dis_va.py lab/kc/kernel-24B119.decompressed 0xfffffff00a02ea60 12
# masked whole-function diff for either site
~/pwnenv/bin/python ~/.hermes/cache/scratch/mask_diff.py \
    lab/kc/kernel-24A446.decompressed 0xfffffff009ff25bc \
    lab/kc/kernel-24B119.decompressed 0xfffffff00a02e7e0 --all
```

Scratch helpers written this session (not repo tools): `dual.py` (kext-aware
dual-build disasm + mask), `search_a.py` (masked-ngram search of A), `storechurn.py`,
`guardlens.py`, all under `~/.hermes/cache/scratch/`. No file outside `results/`
was modified.
