# Consolidated audit — 112477 A/B behavior, confirmed vs suspected memory-safety,
# existing crash evidence, and the remaining scanner false negatives

**Date:** 2026-11-10 · **Image:** `lab/kc/kernel-24A446.decompressed` (A, iOS 27.0.1) and
`lab/kc/kernel-24B119.decompressed` (B, iOS 27.2) · **Device:** MiPhone `iPhone14,6` (T8110), 24A446
**Scope:** read-only static work plus the device runs already recorded on 2026-11-10. No new crashes were
generated for this pass; the crash section reviews the existing `.ips` corpus only.

This is the consolidated answer to: document the exact vulnerable-vs-fixed behavioural difference;
separate confirmed from suspected memory-safety issues; review existing crash evidence without creating
more; audit the remaining scanner false negatives and validate the findings independently; report what is
confirmed, disproven, and unknown — without claiming kernel read/write without direct evidence.

---

## 0. Method and one-line result

| Area | Result |
|---|---|
| Behavioural diff (24A446 → 24B119, IOSurface notify) | **3 functions changed** (insert, purge, purge_virtual); the fix is a client *dead flag* `+0xf1` set on purge and checked before insertion |
| Confirmed memory-safety | the 112477 notify-node lifetime defect and its patch delta (static, high confidence) |
| Suspected | the `112477-class` kernel panic is a *manifestation* of that defect (consistent, not proven causal) |
| Disproven | any kernel read/write primitive from the selector-17 24-byte input (static provenance + device) |
| Unknown | allocator mode; whether any schedule yields corruption beyond a panic; causal link panic↔bug |
| Scanner false negatives | **8 legacy hand sets, all strict subsets of `isa_mnem`**; fixes applied; realized effect measured per scanner (3 changed, 3 inert, 1 latent) |

No kernel read, no kernel write, no `uid 0`, no jailbreak is claimed anywhere below.

---

## 1. Exact behavioural difference — vulnerable (24A446) vs fixed (24B119)

`com.apple.iokit.IOSurface` is present in both kernels with **exactly 1330 functions** each; the eight
functions involved in the notify path pair 1:1 by instruction fingerprint.

| function | A (24A446) | B (24B119) | ratio | change |
|---|---|---|---|---|
| insert | `0x9c5c1c0` (65 ins) | `0x9c98390` (69 ins) | 0.970 | **+4 ins gate** |
| purge | `0x9c5c434` (57 ins) | `0x9c98614` (59 ins) | 0.983 | **+2 ins dead-flag store** |
| purge_virtual | `0x9c613ac` (61 ins) | `0x9c9d594` (61 ins) | 0.918 | **reordered** |
| remove | `0x9c5c2c4` | `0x9c984a4` | 1.000 | identical |
| flagset | `0x9c5e898` | `0x9c9aa80` | 1.000 | identical |
| dtor | `0x9c60fd0` | `0x9c9d1b8` | 1.000 | identical |
| consumer | `0x9c66018` | `0x9ca2200` | 1.000 | identical |
| porttable_helper | `0x9c6599c` | `0x9ca1b84` | 1.000 | identical |

### 1a. The new insertion gate (present only in B)

```
B 0x9c983cc  bl    0x9cac0f4            ; lock
B 0x9c983d0  ldrb  w8, [x21, #0xf1]    ; client->dead_flag
B 0x9c983d4  tbz   w8, #0, 0x9c983e0   ; not dead -> continue linking
B 0x9c983d8  add   w20, w20, #0x1b     ; w20 was 0xe00002bd
B 0x9c983dc  b     0x9c98478           ; return early
```
`x21` is insertion argument 3, the client pointer (`stp x8, x21, [node,#0x50]` stores it at
`node+0x58`). `w20` starts as `mov w20,#0x2bd; movk w20,#0xe000` = `0xe00002bd` (kIOReturnError);
`+0x1b` makes `0xe00002d8` = **kIOReturnNotReady**. So B refuses to link a new notify node for a client
whose dead flag is set.

A's twin (`0x9c5c1c0`) has the same prologue, lock and link path but **no `[client+0xf1]` load and no
gate** — it proceeds straight to the list walk.

### 1b. The new dead-flag store (present only in B)

```
A 0x9c5c458  ldr x0,[x0,#0x150]
A 0x9c5c45c  bl  0x9c6ff0c          ; lock
A 0x9c5c460  ldr x21,[x19,#0x188]   ; <- straight to the list
-                                vs
B 0x9c9863c  bl  0x9cac0f4          ; lock
B 0x9c98640  mov w8, #1
B 0x9c98644  strb w8, [x20, #0xf1] ; <- NEW: client->dead_flag = 1
B 0x9c98648  ldr x21,[x19,#0x188]   ; then the list
```
`x20` is purge argument 1, the client pointer. B marks the client dead as it purges; A does not.

### 1c. purge_virtual reordering (both builds)

Both clear `client+0xf0` (`purge_enabled`; `strb/sturb wzr`) and then run two PAC-guarded indirect calls
(`ldr x16,[client+0xf8]; autda/xpacd; brk #0xc472` guards). The difference is *where the internal purge
runs*:

* **A**: two indirect calls first, then `bl 0x9c5c434` (internal purge) **last**.
* **B**: `strb wzr,[x20,#0xf0]; ldr x0,[x20,#0xe8]; mov x1,x20; bl 0x9c98614` (internal purge) **first**,
  then the two indirect calls. The internal purge is the function that sets the dead flag.

Call-graph confirms the internal purge has exactly **one caller in each build** — purge_virtual itself
(A `bl 0x9c5c434` inside `0x9c613ac`; B `bl 0x9c98614` inside `0x9c9d594`).

### 1d. Cross-check

A byte scan of the whole IOSurface `__text` for `+0xf0`/`+0xf1`:
* `+0xf0` appears in both builds (the pre-existing purge-enabled gate).
* `+0xf1` appears **only in B**, at exactly two sites: the insert gate (`x21`) and the purge store
  (`x20`) — the same object (the client) in both.

**Net:** 27.2 adds a per-client *dead* flag (`client+0xf1`) that `purge` sets and `insert` checks, and it
runs the purge earlier inside `purge_virtual`. On 24A446 nothing sets that flag and nothing checks it, so
an insertion that races a teardown still walks and links against a client whose notify nodes have been —
or are being — purged. That is the lifetime defect the patch closes.

---

## 2. Confirmed vs suspected memory-safety

### Confirmed (evidence is direct and reproducible)
* **The patch delta itself.** Three IOSurface functions differ; the exact inserted instructions are
  listed above and reproduce from both images. High confidence.
* **The lifetime defect by static analysis.** A client's notify node is freed/unlinked while the client
  back-reference is not gated; the fixed build adds a state gate. The object graph and PAC sinks are in
  `results/iosurface_notify_lifetime_verdict_2026-11-10.md`.
* **Reachability from a sandboxed app.** Device: `ioscall 17 pin async` → `IOServiceOpen kr=0x0`,
  `ASYNC sel 17 -> 0x0`; `iosnotify` drove `IOSurfaceClientSetSurfaceNotify` /
  `IOSurfaceClientRemoveSurfaceNotify` to success after teardown (`stale set-success=256 /
  stale remove-success=256`). This is reachability, **not** a fault.

### Suspected (consistent, not proven)
* **The `112477-class` kernel panic is a manifestation of this defect.** The panic frame sits on the
  IOSurface notify consumer under `lck_mtx_lock` (see §3, Sig A), which is exactly the code path the
  fix guards. It is consistent, but a single panic does not establish causation, and the same panic was
  **not** re-reproduced on the device this session.
* **Corruption beyond a panic.** Static reasoning (node freed only inside the unlink critical section,
  `brk #0xbffd` TAILQ guards) argues the outcome is bounded to a panic/DoS. Whether a differently-shaped
  schedule could reach a stale-value dereference rather than a null one is **not** established.

### Disproven (evidence against)
* **A kernel read or write primitive from the selector-17 input.** The handler accepts a fixed 24-byte
  struct (`scalarIn=0 structIn=24`); the field-provenance audit
  (`results/iosurface_selector17_field_provenance_2026-11-10.md`) shows the input supplies neither the
  node address nor the client pointer — those are kernel-held — and the consumer's output argument is a
  kernel stack slot. No store to an attacker-chosen kernel address exists on this path.

### Unknown
* Allocator mode (type-based vs size-based) — not statically provable; the node is a `kalloc_type` object
  with 1 alloc / 2 free sites (`results/iosurface_112477_allocator_resolution_2026-11-10.md`).
* Whether Sig A is causal or coincidental.
* Behaviour on the fixed build (24B119 was not booted; the fix is inferred statically).

---

## 3. Existing crash evidence — static review (no new crashes)

**Corpus:** 644 `.ips` files across `results/panic_pulls_2026-11-07/`,
`lab/tmp_work/panic_baseline_84495/` (+`Retired/`), `results/crash_pulls_2026-11-01/`. Full dump:
`results/crash_evidence_static_review_2026-11-10.txt`.

**10 kernel-type reports resolve to exactly 2 signatures; 634 are userland.**

### Sig A — `112477-class` (IOSurface notify delivery)
```
pc  0xfffffff048496014 -> static 0xa24a014   lck_mtx_lock  (data-abort on the lock CAS)
lr  0xfffffff047eb2060 -> static 0x9c66060   IOSurface notify consumer  (reachable from insert)
esr 0x96000005   far 0x8      (WnR=0  DFSC=0x5 -> translation fault, 8-byte RMW load)
```
Reports: `2026-11-07 18:57:35` and `2026-11-08 15:02:27` (plus the companion `panic-base+socd` view of
the first). Frame map: `results/panic_triage_2026-11-07_185735.md`.

### Sig B — AppleAVD / AVE (a **different** bug, distinct from all studied CVEs)
```
pc  0xfffffff0435b3d48 -> static 0x83c7d48   AppleAVDUserClient::AppleAVDUserClient+0x1e878
lr  0xfffffff0436c9c84 -> static 0x84ddc84   AVE_HwC::AVE_HwC+0x19b48
esr 0x96000046   far 0x59     (WnR=1  DFSC=0x6 -> write abort to near-NULL 0x59)
```
Reports: `2026-11-01` and `2026-11-08` (×2). This is a kernel **write** abort, but to a near-NULL
constant address — a DoS, **not** a controlled/attacker-directed write.

### Everything else
634 userland reports (bug types 309/226/313/298/…): Swift assertion faults, bad `CFDictionary` in
`IORegistryEntryCreateCFProperties` / `IOCFUnserializeBinary`, `IOSurfaceAcceleratorTransferSurface`
property crashes, and IPC-race assertions in the helper/daemons. **None is a kernel memory-safety
event.** Classifier: `lab/classify_84495_crash.py` (labels `112477-class` vs the AppleAVE2 KV).

**Reading:** the corpus contains one panic signature consistent with 112477 (Sig A) and one unrelated
kernel write-abort DoS (Sig B). Neither demonstrates a controllable kernel read or write.

---

## 4. Scanner false-negative audit + independent validation

**Rule enforced:** store/load membership must come from one central predicate, `lab/kc/isa_mnem.py`, not
hand-enumerated lists. The central predicate gained two helpers used by the remaining scanners:
`is_atomic_rmw(mnemonic)` and `is_pair_memory(mnemonic)` (plus self-tests).

### 4a. Independent surface measurement
`lab/kc/audit_mnem_sets.py` disassembles the **entire** 24A446 image (com.apple.kernel `__TEXT_EXEC`
plus all 258 kext `__text` regions = 12,951,104 instructions) and, for each legacy set, counts what the
hand list matches vs what `isa_mnem` matches. Output:
`results/scanner_false_negative_surface_2026-11-10.txt`.

| scanner / legacy set | legacy | isa_mnem | extra (false-negative surface) | dominant missed families |
|---|---|---|---|---|
| `classify_tables.py:63` args-load | 1,666,495 | 2,123,168 | **+456,673** | `ldp` 402,815; `cas*`, `ldadd*`, `ldursb` |
| `copyin_dst.py:180` dst=MEM | 2,068,394 | 2,123,168 | **+54,774** | `casl/casa`, `ldadd*`, `ldurb`, `ldxr` |
| `vamap.py:128` mem-op | 2,273,002 | 3,360,593 | **+1,087,591** | `stp` 622,020; `ldp` 402,815; atomics |
| `verify_ghidra_leads.py:107` store | 1,176,488 | 1,280,502 | **+104,014** | `stur` 55,212; `cas*`, `ldadd*` |
| `necp_tlv_stores.py:37` store mark | 554,468 | 1,280,502 | **+726,034** | `stp`, `stur`, atomics |
| `delta_string_fingerprint.py:130` scalar ld | 1,609,916 | 2,123,168 | **+513,252** | `ldp`, `ldur`, `ldrsw` |
| `elimination_verify.py` RMW (atom) | 42,375 | 43,077 | **+702** | `ldaddh`, `ldseth`, `casp`, `swpb` |
| `elimination_verify.py` PAIRMEM | 1,024,836 | 1,024,949 | **+113** | `casp`, `stnp`, `ldnp` |

In every case `legacy ⊆ isa_mnem` — **zero** instructions matched by a hand list but not by the
predicate (no regression surface). The blind spots are whole instruction families, dominated by the pair
ops (`stp`/`ldp`) and the atomic RMW byte/half/pair forms.

### 4b. Fixes applied (central predicate only)
* `classify_tables.py` — `is_load` + locate the memory operand **by type** (a pair load `ldp x8,x9,[x2,#off]`
  carries it at `ops[2]`, so the old `ops[1]` assumption missed pair loads even if listed).
* `copyin_dst.py` — `is_load` for the MEM class and the x1-destination test.
* `vamap.py` — `is_memory_op` for detection, `is_load` (+ pair dests) for invalidation.
* `verify_ghidra_leads.py` — `is_store` for the x12 store-shape test.
* `necp_tlv_stores.py` — `is_store` for the STORE mark.
* `delta_string_fingerprint.py`, `fn_strings.py` — `is_load` minus the vector `ld1..ld4`
  (a deliberate scalar refinement, documented). Additionally both tools were rewritten to track a
  register **value** map (`adrp` installs the page; `add xD,xS,#imm` installs `val[xS]+imm` including
  write-backs) with **clobber invalidation** on every other definition, and the dead `adrp+ldr` regex was
  repaired (see §4c and the addendum in `results/scanner_fix_verification_2026-11-10.txt`).
* `elimination_verify.py` — `is_atomic_rmw` / `is_pair_memory` replace the `RMW`/`PAIRMEM` sets.

All 10 touched files pass `py_compile` and import cleanly; `isa_mnem` self-test passes.

### 4c. Realized effect, measured (not assumed)
`results/scanner_fix_verification_2026-11-10.txt`

| scanner | realized delta on the available input | status |
|---|---|---|
| `necp_tlv_stores.py` | STORE marks 14 → **36** (`stp`, `stur`, `casl`, `casa`) | **changed** |
| `elimination_verify.py` | 148 rows; **2/148** corrected (a byte/half RMW reclassified load→atom, object-read weight −1 each); **0** verdict changes | **changed** |
| `copyin_dst.py` | 420 sites, class histogram identical; per-site diff empty | inert |
| `verify_ghidra_leads.py` | byte-identical output | inert |
| `classify_tables.py` | 84 tables, REAL 33→33; 0 entry changes | inert |
| `delta_string_fingerprint.py`, `fn_strings.py` | distinct literals 14,989 → **14,692**; 826 per-site losses, all with a reassigned base — **0 regressions**; recovers the 1,908 the page map missed | **changed** |
| `vamap.py` | no in-repo consumer | latent |

**Honest reading:** the family surface is large, but on the inputs that exist today only
`necp_tlv_stores`, `elimination_verify`, and the two cstring tools change their output; the rest had a latent
blind spot that does not fire on this corpus. "Inert on this input" is not "the set was correct" — it means
the missed families did not occur where those scanners look on these inputs. The cstring change was the only
one that could have *lost* previously-found results, so it was validated explicitly (826 losses, all from a
register the code had already reassigned; **0 regressions**).

---

## 5. Confirmed / disproven / unknown (summary)

**Confirmed**
1. 24B119 adds a client dead flag `+0xf1`: set in `purge`, checked in `insert` (returns `0xe00002d8`);
   `+0xf1` exists nowhere in the A (24A446) IOSurface text.
2. 24B119 moves the internal purge to the front of `purge_virtual`.
3. Selector 17 (notify) is reachable from a `uid-501` app; its notify paths execute at scale on 24A446.
4. The eight legacy scanner sets are strict subsets of `isa_mnem` (measured over 12.95M instructions).
5. The `.ips` corpus holds two kernel signatures (A = 112477-class IOSurface notify; B = AppleAVD/AVE
   near-NULL write) plus 634 userland crashes.

**Disproven**
1. Any kernel read or write primitive from the selector-17 24-byte input.
2. Any controlled-write conclusion from Sig B — it is a near-NULL DoS.
3. Any of the 634 userland crashes being kernel memory-safety.

**Unknown / not established**
1. Allocator mode for the notify node.
2. Whether the race yields anything beyond a panic.
3. Causal link between Sig A and 112477 (consistent, unproven; not re-reproduced this session).
4. Fixed-side (24B119) runtime behaviour (not booted).

---

## 6. Artifacts (committed in the scanner/cstring-tool audit commit — see `git log`)

| Path | Contents |
|---|---|
| `results/audit_consolidated_112477_behavior_and_scanners_2026-11-10.md` | this report |
| `results/scanner_false_negative_surface_2026-11-10.txt` | per-set legacy vs isa_mnem, whole image |
| `results/scanner_fix_verification_2026-11-10.txt` | realized before/after per scanner |
| `results/crash_evidence_static_review_2026-11-10.txt` | 644-file corpus → 2 signatures |
| `lab/kc/isa_mnem.py` | central predicate (+ `is_atomic_rmw`, `is_pair_memory`, self-test) |
| `lab/kc/audit_mnem_sets.py` | the independent surface measurement tool |
| `lab/kc/{classify_tables,copyin_dst,vamap,verify_ghidra_leads,delta_string_fingerprint,fn_strings,necp_tlv_stores,elimination_verify}.py` | scanners routed through `isa_mnem` |
| `results/device_test_112477_2026-11-10*.log` | the device runs referenced in §2 |
| `results/iosurface_notify_lifetime_verdict_2026-11-10.md`, `results/panic_triage_2026-11-07_185735.md` | prior static basis |

**Reproduce:** `venv/bin/python lab/kc/audit_mnem_sets.py`; `venv/bin/python lab/kc/isa_mnem.py`;
`venv/bin/python lab/kc/necp_tlv_stores.py | grep -c STORE`.

Prior tooling report (`results/tooling_false_negatives_and_112477_reopen_2026-11-10.md`) covers the
earlier 1A/1B/1C fixes; this pass covers the remaining scanners. All work here is **uncommitted**.
