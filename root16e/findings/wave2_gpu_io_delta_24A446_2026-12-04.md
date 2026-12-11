<!--
[INPUT]: iPhone17,5 kernelcaches 24A446 (target) and 24B156 (fix oracle);
         lab/kc/kext_semdiff.py (function pairing), lab/kc/bounddelta_sweep.py
         (BOUND/TRAP classifier), scratch census.py and guardsig.py
         (register-agnostic new-constant pass); wave-1 baselines
         wave1_m2scaler_full_2026-12-04.md, wave1_agx_extmethod_2026-12-04.md;
         root16e/findings/rebase_24A446_2026-12-04.md (liveness rule).
[OUTPUT]: per-kext changed-function census for the 7 owned kexts over
          24A446->24B156, the shortlist of every changed function that adds a
          NEW compare-immediate or conditional-branch shape, and the per-row
          verdict "caller-influenced bound / internal bound / not-a-bound /
          already-fixed-before-target".
[POS]: wave-2 host-only delta sweep for the root16e GPU/IO workstream. Answers
       one question: does the 27.2 churn add a bound ADDRESSED to a
       caller-influenced index/length that is absent on the device build
       24A446? Extends the wave-1 kext baselines, does not restate them.
-->

# Wave-2 GPU/IO delta 24A446 -> 24B156 — new-bound census

Scope: the 7 kexts owned by this subagent on campaign target **24A446**
(`27.0.1`): `AGXG17P`, `IOSurface`, `IOGPUFamily`, `AppleJPEGDriver`,
`AppleM2ScalerCSCDriver`, `AppleSEPKeyStore`, `IONVMeFamily`. Fix oracle
**24B156** (`27.2.1`). Host-only: no device contact, no reboot, no runtime probe.

Kernelcache paths:
- target: `lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5`
- oracle: `lab/kc/27.2.1/24B156__iPhone17,5/kernelcache.release.iPhone17,5`

---

## 0. Verdict up front

**No new caller-influenced index or length bound is added at 24B156 on any of
the 7 owned kexts.** Every changed function that introduces a new
compare-immediate or a new conditional-branch shape resolves to one of:

1. **internal bound** — a loop counter, a per-object sequence counter, or a
   compile-time table size, not a value derived from `structureInput`/`size`;
2. **selector-set extension** — the entry guard on a method-dispatch `cmp
   w2,#N; b.hi` was *widened* (old `#9` -> new `#0x14`), i.e. a **relaxation**,
   not a tightening;
3. **not-a-bound** — the "new constant" is a shift amount (`lsr #4`), a flags
   mask test, or a function-boundary split artifact; or
4. **PAC/auth or relocation churn** — arm64e `movk .../aut*/blraa`/`brk`
   re-registration and `adrp` target movement, which changes raw bytes but adds
   no comparison.

The 27.2 churn on the three focus kexts (`AppleM2ScalerCSCDriver` 90 changed,
`AGXG17P` 72 changed, `AppleSEPKeyStore` 23 changed) contains **no new bound
that is absent from the wave-1 `23E254 -> 24A446` comparison**. The added
constants on those kexts are `{0,0x10,0x20}`, `{0xf,7}`, `{0x14,6}`,
`{0x24,0x28}`, `{0x1d,0x21,0x24,0x28}`, `{4}` (AGX) and `{0,0x10,0x20}`, `{1}`,
`{8}` (M2Scaler) and `{2}`, `{0}` (SEP) — all classified in §3.

---

## 1. Method

Two independent diff engines and one register-agnostic filter, all run in
`venv`:

- `lab/kc/kext_semdiff.py` — hash-aligned function pairing over LC_FUNCTION_STARTS
  bodies; the pairing used by every candidate below.
- `lab/kc/bounddelta_sweep.py` — classifies each changed pair's inserted run as
  `BOUND` (`cmp`+cond-branch pair), `BOUND+MUL`, `TRAP` (`brk` inserted), or
  `OTHER`. This is the campaign driver and produces the candidate pool.
- scratch `census.py` — for every changed pair, the **set difference** of
  compare-immediates (`cmp/cmn/subs/ands/tst/ccmp/ccmn`) NEW minus OLD,
  register-agnostic. This is the definitive "new constant" census.
- scratch `guardsig.py` — the register-agnostic `(imm, cond)` set difference of
  the whole function body, used to reject churn that merely renames registers.

**Why not a raw disasm diff.** `kext_semdiff.loose()` canonicalizes branch
targets but keeps register names, so a pure register reallocation makes every
line "differ" (some 27.2 functions are 100% renamed). A real-operand diff
instead flags every branch because target addresses move with layout. Both
produce false "new guard" hits. Comparing only the *set of immediate constants*
consumed by compares, plus the *set of conditional-branch mnemonics*, is
invariant to both register renaming and address movement: a genuinely new bound
is an `(imm, cond)` present in NEW and absent in OLD.

Naming caveat (unchanged from wave 1): the `plus.json` symbol map does not
contain the changed function VAs. Names below are transferred by mnemonic key
or read from the enclosing/adjacent symbol range; they are context, not proof.

---

## 2. Per-kext changed-function census (24A446 -> 24B156)

Engine: `lab/kc/bounddelta_sweep.py` (kept/changed) cross-checked against
`results/rebase_24A446_kext_delta_2026-12-04.txt` (paired / seq-changed /
removed / added). `pairs_with_new_cmp_const` is the `census.py` result.

| kext | funcs O->N | paired | seq-changed | removed | added | changed pairs w/ NEW cmp-const |
|---|---|---|---|---|---|---|
| AGXG17P | 3121->3142 | 3120 | 72 | 1 | 22 | 6 |
| IOSurface | 1330->1330 | 1330 | 8 | 0 | 0 | 0 |
| IOGPUFamily | 2002->2004 | 2001 | 16 | 1 | 3 | 0 |
| AppleJPEGDriver | 1807->1807 | 1807 | 3 | 0 | 0 | 0 |
| AppleM2ScalerCSCDriver | 10262->10276 | 10251 | 90 | 11 | 25 | 6 |
| AppleSEPKeyStore | 1058->1060 | 1044 | 23 | 14 | 16 | 2 |
| IONVMeFamily | 3589->3556 | 3552 | 28 | 37 | 4 | 0 |

Three-way status (`x3status.py`; PURE = equal `23E254->24A446`, changed
`24A446->24B156`; BOTH = changed in both comparisons):

| kext | PURE-27.2 | changed-in-both |
|---|---|---|
| AGXG17P | 4 | 66 |
| AppleM2ScalerCSCDriver | 9 | 38 |
| AppleSEPKeyStore | 2 | 20 |
| IONVMeFamily | 1 | 23 |
| IOSurface | 0 | 8 |
| IOGPUFamily | 0 | 15 |
| AppleJPEGDriver | 0 | 2 |

The PURE-27.2 functions are all tiny relocation/boundary artifacts (e.g. SEP
`0x95e14c4`, IONVMe `0xa217c3c`). The actionable pool is the changed-in-both
set — functions already touched by the 27.0 churn that the 27.2 sweep touched
again.

Full candidate census: scratch `bdsweep_24A446_24B156.txt` and
`census_all.txt` (16 pairs with any new compare-constant, across all 7 kexts).

---

## 3. Candidate-bound shortlist — every new-constant pair resolved

`dumpside.py` dumps old and new bodies; contexts below are the actual decoded
instructions. "Branch" gives the guard as encoded.

### 3.1 AGXG17P

**(A) `0xfffffff00845f038 -> 0xfffffff00846b270`** (2887->3001 ins; BOUND/TRAP)
- NEW consts `{0xf, 7}`.
- `cmp w20,#7` at `0x846bac0` is a **state-machine selector**: the same
  block sets `mov w20,#5/6/7/0xc` and then `adrp/add` to different string
  targets (`0x...1349fd`/`0x...134a3d`) before a common join `0x846be4c`.
  `mov w20,#7` -> `adrp x25,#0xfffffff007134000; add x25,#0xa3d`.
- `cmp w8,#0xf` at `0x846d9e8` guards a **per-object counter at client+0x4d8**:
  `ldr w8,[x23,#0x4d8]; cmp w8,#0xf; b.hi 0x846d970; add w9,w8,#1;
  str w9,[x23,#0x4d8]`. The bounded value is an internal monotonic counter, not
  a caller length/index. (Old `cmp w8,#0x10` at `0x845f2d0` is an unrelated
  site: `ldrb w8,[x8,#0x4a9]; and w8,w8,#0x12; cmp w8,#0x10` — a flags test.)
- **Verdict: NOT a caller-influenced bound.** State selector + internal
  counter clamp.

**(B) `0xfffffff008478514 -> 0xfffffff008484728`** (548->601; TRAP) and
**(C) `0xfffffff00847d844 -> 0xfffffff00848a290`** (247->258; BOUND)
- Both add `{0x14, 6}`. Old entry guard was `cmp w2,#9; b.hi <reject>`; NEW is
  `cmp w2,#0x14; b.hi <reject>` (e.g. `0x848a2c4`). This is the external-method
  **selector count widening from 10 to 21** — the guard is exactly the dispatch
  entry that `wave1_agx_extmethod_2026-12-04.md` enumerated. New `#6` is a
  selector compare inside the widened switch.
- **Verdict: SELECTOR-SET EXTENSION (relaxation), not a new bound.**

**(D) `0xfffffff0084b1538 -> 0xfffffff0084be674`** (236->239)
- NEW consts `{0x24,0x28}` from `cmp x21,#0x28; b.eq` (loop end) and
  `cmp x21,#0x24; b.ls` (selects a fallback name for table index > 0x24). Local
  loop counter over a compile-time GPU table; loop lengthened 0x25->0x28 with
  the table. **Verdict: internal table/loop bound.**

**(E) `0xfffffff00851157c -> 0xfffffff00851e9dc`** (4765->4769)
- NEW consts `{0x1d,0x21,0x24,0x28}` all live in one block
  (`0x8523360..0x85233ac`): `mov x23,#0; cmp x23,#0x24; b.hi; ldr x2,[x21,x23,lsl #3];
  cmp x23,#0x1d; b.eq; cmp x2,#0x21; b.eq; ... add x23,x23,#1; cmp x23,#0x28; b.ne`.
  Iterates a **compile-time string/pointer table** at `0xfffffff007127370`
  (and `0x...727498`) of 0x28 entries; a special-case skip at index 0x1d and a
  value filter `==0x21`. Caller-supplied index absent. **Verdict: internal
  table bound.**

**(F) `0xfffffff0085283f8 -> 0xfffffff00853647c`** (224->232)
- NEW const `{4}` is the `lsr #4` in `cmp x8, x0, lsr #4` (a size-class
  comparison), not a bound immediate; the cmp-immediate set is otherwise
  identical modulo register renaming. **Verdict: not-a-bound (shift constant /
  churn).**

### 3.2 AppleM2ScalerCSCDriver

**(G) `0xfffffff00906b998 -> 0xfffffff0090a6b04`** (66->175; full rewrite)
- NEW consts `{0,0x10,0x20}`. Old body was a **fixed 16-entry teardown loop**
  (`mov w9,#0x10` iterated by `subs x9,x9,#1; b.ne` at `0x906b9e8`, filling
  structs at `+0x300`). The census missed the old `#0x10` because it was a
  `mov`, not a `cmp`. NEW uses `cmp x9,#0x10`/`cmp x22,#0x10` loop shapes and
  `tst w28,#0x20` bit tests. **Verdict: fixed loop count + flags test, not a
  caller bound.** (Adjacent name: `IOPearlSharedMemoryTransferQueue::...`.)

**(H) `0xfffffff00906d2c8 -> 0xfffffff0090a861c`** (49->55)
- NEW const `{1}`; cmp sites are `cmp x9,x20` (NEW) vs `cmp x9,x21` (OLD) — a
  register rename with no new immediate in the guard. **Verdict: churn.**

**(I) `0xfffffff0090c62b8 -> 0xfffffff009101910`**, **(J) `...90c6bf4 ->
9010227c`**, **(K) `...90c7010 -> 901026c8`** (each ~+12 ins)
- Each NEW const `{1}`; cmp-immediate sets identical otherwise. **Verdict:
  register-rename / PAC churn.**

**(L) `0xfffffff009113e00 -> 0xfffffff00914f4fc`** (364->301; NEW `{8}`;
old `{2,4}` removed)
- Same loop, re-expressed with element byte-stride. OLD tail: `add x19,x19,#1;
  cmp x19,#2; b.ne` (2 iterations). NEW tail: `add x19,x19,#4; cmp x19,#8;
  b.ne` (offsets 0,4 -> stop at 8 = 2 iterations). **Verdict: loop-counter
  re-expression, identical trip count, not a caller bound.**

Cross-checked from the sweep's broader candidate pool (no new cmp-const, so
absent from census): `0x9089a80`, `0x90bedb8`, `0x90eac74`, `0x9115744`,
`0x912ad0c`, `0x9184b10` — guardsig NEW-ONLY empty; inserted runs are
PAC/auth (`movk x16,#imm; aut*/blraa`), retry loops (`subs wN,wN,#1; cbnz`),
`adrp` relocation, or `csel ...,eq` PAC selection. **Verdict: not bounds.**

### 3.3 AppleSEPKeyStore

**(M) `0xfffffff0095d5a50 -> 0xfffffff009614698`** (154->156; NEW `{2}`)
- `cmp w8,#2` extends an existing **state machine** (the wave-1-verified
  `cmp w8,#2` state compare); not a memory bound. **Verdict: state-machine
  extension.**

**(N) `0xfffffff0095e14c4 -> 0xfffffff00962017c`** (7->4)
- Pure-27.2 boundary split: OLD body is the **tail** of a PAC-checked
  address-select (`add x21,x20,w1,sxtw; movk x16,#0x2bad,lsl #48; csel
  x21,x21,x16,eq`); NEW body is a separate `cmp w0,#0; csetm w23,ne; ret`
  fragment. The new `{0}` is `cmp w0,#0`, not a bound. The `0x144` guard
  previously flagged at `0x95e0380` is confirmed pre-existing at 24A446
  (`cmp w19,#0x144`, register-renamed from `w1`). **Verdict: split artifact /
  churn.**

### 3.4 Other owned kexts
- `IOSurface`, `IOGPUFamily`, `AppleJPEGDriver`, `IONVMeFamily`: **zero** changed
  pairs introduce a new compare-constant (`census.py`).
- `IONVMeFamily 0xa2172ec` (from the sweep pool): inserted run is `cmp`+`csel`
  PAC selection, no conditional branch; guardsig NEW-ONLY empty. **Not a bound.**
- `AppleJPEGDriver 0x9030510`: no guard hunk, churn only.

---

## 4. Special focus — does the 27.2 churn hold a NEW bound absent at 27.0?

Question: for M2Scaler (90), AGX (72), SEP (23), is any added constant a bound
that did **not** exist in the wave-1 `23E254 -> 24A446` comparison (i.e. a fix
introduced only at 27.2, which would leave 24A446 live)?

- **AGXG17P** — the 6 new-constant pairs are the selector-count widening
  (`#9 -> #0x14`), the state-machine selector, the internal counter (`#0xf`),
  the GPU table growth (`0x24/0x28`), the string-table iteration
  (`0x1d/0x21/0x24/0x28`), and a shift constant. All are present as the *same
  guard shape* at 24A446 (register-renamed); all are `BOTH` (already touched in
  23E254->24A446). None is a caller length/index.
- **AppleM2ScalerCSCDriver** — the added constants are a fixed loop count
  (`#0x10`), bit tests (`#0x20`), and a loop-counter re-expression (`#2 -> #8`,
  same trip count). Wave-1 already recorded that on the M2Scaler external-method
  surface only the sel10 guard and the sel11 clamp changed across
  `23E254->24A446`; **no selector surface gained a new bound at 27.2**. All six
  census pairs are `BOTH`.
- **AppleSEPKeyStore** — added constants are the state-machine value `#2` and a
  split-fragment `#0`; the `0x144` guard is pre-existing at 24A446. No new bound.

**Answer: no.** The 27.2 added constants on the three focus kexts are internal
bounds, selector relaxation, or split/PAC churn; none is a caller-influenced
index/length bound, and none is newly introduced after 24A446.

---

## 5. Ranked verdict (live-on-24A446 vs already-fixed)

Ranked by "distance from a real caller-influenced bound", best candidate first.

| # | pair | new const(s) | class | live on 24A446? |
|---|---|---|---|---|
| 1 | AGX `0x845f038->0x846b270` | `{0xf,7}` | internal counter + state selector | No — not caller-influenced, and guard shape already present |
| 2 | AGX `0x84b1538->0x84be674` | `{0x24,0x28}` | internal GPU-table/loop bound | No — internal |
| 3 | AGX `0x851157c->0x851e9dc` | `{0x1d,0x21,0x24,0x28}` | internal string-table iteration | No — internal |
| 4 | AGX `0x8478514`, `0x847d844` | `{0x14,6}` | selector-set widening (`#9->#0x14`) | No — relaxation |
| 5 | M2S `0x9113e00->0x914f4fc` | `{8}` (old `{2,4}`) | loop-counter re-expression | No — same trip count |
| 6 | M2S `0x906b998->0x90a6b04` | `{0,0x10,0x20}` | fixed loop count + bit test | No |
| 7 | SEP `0x95d5a50->0x9614698` | `{2}` | state-machine extension | No |
| 8 | SEP `0x95e14c4->0x962017c` | `{0}` | boundary-split artifact | No |
| 9 | AGX `0x85283f8->0x853647c` | `{4}` | shift constant (`lsr #4`) | No |
| 10 | M2S `0x9{06d2c8,c62b8,c6bf4,c7010}`, others | `{1}` | register-rename / PAC churn | No |
| — | IOSurface / IOGPUFamily / JPEG / NVMe | none | no new constant | — |

**No row is a new caller-influenced bound.** Nothing in this delta reopens any
wave-1 lead in these 7 kexts, and nothing adds a fresh guard over
`structureInput`/`size` on the app-reachable paths
(`AGXAcceleratorG17P`, `AppleM2ScalerCSCDriver`, `IOSurfaceRoot`,
`AppleJPEGDriver`, `AppleKeyStore`).

---

## 6. Exact commands

```sh
KC=lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5
KN=lab/kc/27.2.1/24B156__iPhone17,5/kernelcache.release.iPhone17,5
S=/private/var/folders/pk/svbtr4r914q3cry634c3p_v80000gn/T/opencode/wave2

# function pairing + BOUND/TRAP classifier (candidate pool)
venv/bin/python lab/kc/kext_semdiff.py   "$KC" "$KN" > $S/semdiff_24A446_24B156.txt
venv/bin/python lab/kc/bounddelta_sweep.py "$KC" "$KN" > $S/bdsweep_24A446_24B156.txt

# definitive new-constant census (register-agnostic set difference)
venv/bin/python $S/census.py "$KC" "$KN" > $S/census_all.txt

# register-agnostic (imm,cond) set difference over the shortlist
venv/bin/python $S/guardsig.py  > $S/guardsig_all.txt

# three-way status (pure-27.2 vs changed-in-both) for liveness classing
venv/bin/python $S/x3status.py  > $S/x3status_all.txt

# per-candidate old/new body dump (full VAs, 0xfffffff0 prefix required)
venv/bin/python $S/dumpside.py "$KC" AGXG17P 0xfffffff00845f038
venv/bin/python $S/dumpside.py "$KN" AGXG17P 0xfffffff00846b270
venv/bin/python $S/dumpside.py "$KC" AppleM2ScalerCSCDriver 0xfffffff009113e00
venv/bin/python $S/dumpside.py "$KN" AppleM2ScalerCSCDriver 0xfffffff00914f4fc
```

---

## 7. Unresolved / limits

- Function **names** for the changed VAs are not in `plus.json`; the labels in
  §3 are transferred by mnemonic key and are context, not proof of identity.
- Diffs are **static**. No candidate was executed; "not caller-influenced" is a
  dataflow reading of the decoded body, not a runtime observation.
- This report covers only the 7 owned kexts. The delta matrix shows larger
  churn in `AppleH16ANEInterface`, `AppleMobileDispH17P-DCP`,
  `IOMobileGraphicsFamily-DCP`, and `AppleDCP`; those are owned by other wave-2
  subagents.
- 24C5058a (27.3 beta) was not swept here; the 27.2 result is stable enough that
  a 27.3 re-sweep is only needed if 27.3 adds kexts, which it does not for these
  7.

RUNG: wave2-gpu-io-delta 24A446->24B156 — no new caller-influenced bound in the 7 owned kexts; verdict NO-LIVE-BOUND
FILE: root16e/findings/wave2_gpu_io_delta_24A446_2026-12-04.md
