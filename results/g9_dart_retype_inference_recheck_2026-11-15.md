# G9 — DART-side retype-invariant inference re-check (2026-11-15)

Host-only. No device interaction. Does not edit `docs/GREY_AREAS.md` / `STATUS.md`.

**Claim under review [I]:** 27.2 DART-side KC changes are **not** a new retype-time invariant against stale GMMU mappings; race hardening for the SPTM retype TOCTOU is **SPTM-side** (FINDINGS §A–C), with DART kext deltas limited to config/predicate plumbing (FINDINGS §D; CLAUDE.md `kc_dart_diff` bullet).

**Inputs used [O]:**
| Source | Status |
|--------|--------|
| `docs/GREY_AREAS.md` §G9 | read |
| `docs/analysis/FINDINGS_27.0.1_to_27.2.md` §D | read (root `FINDINGS_…` duplicate matches) |
| `lab/kc_dart_diff.py` | present |
| `reports/iodart_got_helpers_24A446.md` | read (§10.4 GOT VA resolve; **names still open**) |
| `/tmp/kc24a/*.funcdiff.txt` | **absent** — rely on FINDINGS §D + live KC |
| `lab/kc/iodartfamily.text.asm` | on disk; 8× `bl 0xfffffff00993f768` |
| `sptm-resources/lab/kc/kernel.decompressed` | Darwin 27.2.0 / `xnu-13432.40.177.0.3~16` (27.2-era KC used for stub re-disasm) |

---

## 1. Two observed deltas (restated)

### Delta A — `AppleT8110DART` (+0x38 / +2 functions) [O]

FINDINGS §D: 170 → 172 functions, 170 identical; growth = two 7-instr accessor stubs at 27.2 `0xfffffff0093dacbc` / `0xfffffff0093dacd8`.

**Re-disassembled this session from `kernel.decompressed` [O]:**

```
0xfffffff0093dacbc: bti c
0xfffffff0093dacc0: ldrb w8, [x0, #0xc6d]
0xfffffff0093dacc4: tbz  w8, #0, ret
0xfffffff0093dacc8: adrp x8, 0xfffffff00af97000
0xfffffff0093daccc: ldr  x0, [x8, #0x7f8]
0xfffffff0093dacd0: b    0xfffffff0093dc628   ; adjacent __auth_stubs entry

0xfffffff0093dacd8: bti c
… same gate on [x0,#0xc6d] …
0xfffffff0093dacec: b    0xfffffff0093dc638   ; next __auth_stubs entry
```

Auth-stub targets are standard GOT braa trampolines → `__auth_got` slots `0xfffffff007f40580` / `0xfffffff007f40588` (raw chained qwords present; **no symbol names**). Shape = **config byte gate → tail-call external helper**. No `bl`/`adrp` refs from within `__text` (vtable-referenced) — matches FINDINGS.

**Negative string scan on this kext’s `__cstring` [O]:** absent: `retype`, `tlbi`/`TLBI`, `gmmu`/`GMMU`, `refcnt`, `Dekker`, `iommu_read`, `verify-gmmu`, `issue-gmmu`, `UNGANG`. Present (pre-existing DART surface, not new 27.2 retype strings): `pmap_iommu_iovmalloc…`, `VERIFY failed`, `GAPF`, `allow-pte-remap`.

### Delta B — `IODARTFamily` (1 changed function; +predicate site) [O]

FINDINGS §D: 382 → 382 functions, 380 identical; sole change inserts at `0xfffffff00993f69c`:

```
bl   0xfffffff00993f768          ; predicate
tbnz w0, #0, 0xfffffff00993f6c0  ; predicate==1 → skip
… (x19, 0, 4, 0) …
bl   0xfffffff00993f830          ; pre-existing callee, now conditional
```

**On-disk asm confirms [O]** (`lab/kc/iodartfamily.text.asm`):
- Insert site and `(w1=0, w2=4, w3=0)` call match FINDINGS.
- Predicate `0xfffffff00993f768`: returns 0 if `[x0+0x640]==NULL` or `([x0+0x651]&1)==0`; else 1 (optional slow path at `+0x1e0` bit still returns 1 after log stubs) — **debug/log-gate shape**, not IOMMU-refcount / TLBI / Dekker.
- Exactly **8** `bl` sites to `0xfffffff00993f768` in the 27.2 asm dump (FINDINGS: 7 in 24A → 8 in 27.2).

---

## 2. Retype invariant vs config/predicate plumbing

| Mechanism that closes the SPTM retype race (FINDINGS §A–C) [O] | Present in DART deltas? |
|---------------------------------------------------------------|-------------------------|
| `iommu_read_refcnt` FTE gate | **No** — SPTM strings/code only |
| GMMU TLBI verification / status-token drain | **No** — SPTM + DT `verify-gmmu-tlbis-at-sync` |
| Dekker serialization | **No** — SPTM |
| GAPF `relaxed_rw` + `allow_pte_remap` refusal | SPTM assert; DART still *exposes* `allow-pte-remap` DT token in cstrings, not a new retype gate |

**Argument [I] (unchanged grade):** Delta A is opt-in config accessors through auth stubs; Delta B *narrows* when an already-existing `(obj,0,4,0)` helper runs, gated on a pre-existing log-object predicate. Neither inserts a check that a page’s GMMU mapping is drained / IOMMU-read-refs are zero before a protected retype. That matches “no new DART-side retype-path invariant” as a **reading**, not as a fully named callee proof.

**What is already [O]:** the *instruction-level* content of the two deltas; completeness of the function-level `__text` diff for these two components (tooling + FINDINGS counts); absence of the SPTM-named retype-hardening strings in `AppleT8110DART` cstrings.

**What stays [I]:** that the auth-stub / GOT callees and `IODARTFamily` `0x…993f830` are *unrelated* to retype drain (field meanings `+0xc6d`, `+0x640`, `+0x651` remain decompiler-grade); that no out-of-`__text` / other-kext DART path adds a parallel invariant.

---

## 3. What would promote [I] → [O]

GREY_AREAS §G9 / §G8 fork names **GOT-helper symbolication** as the standing verification. Status vs that bar:

| Check | Status 2026-11-15 |
|-------|-------------------|
| IODARTClient GOT stubs `0x…994ab54` / `0x…994ae54` → VA targets | **Done [O]** (`reports/iodart_got_helpers_24A446.md`) |
| Human-readable **symbol names** for those targets | **Open** (encoded symtab still unidentified; one landing pad NOP sled, other looks like shared PA/`"IOSK"` page-metadata path [I]) |
| Name / role of AppleT8110DART stub GOT slots `0x…7f40580` / `0x…7f40588` | **Open** — required to prove stubs ≠ retype/GMMU drain |
| Full characterization of guarded callee `0x…993f830` (string xref / callers / side effects) | **Open** — required to prove skip is log/config only |
| Caller-graph proof that no DART entry on the DMA/retype path gained a drain/refcount check outside these diffs | **Open** (FINDINGS “What this still cannot show”) |

**Promotion recipe (any one strong path):**
1. Symbolicate (or string-pin) the two T8110DART auth_got targets → show they are unrelated to retype/TLBI/refcnt; **and**
2. Symbolicate or fully body-classify `IODARTFamily` `0x…993f830` → show it is not a GMMU drain / mapping-validity gate; **and/or**
3. Exhaustive negative: no new DART/IODARTFamily assert or call edge into SPTM retype/UAT-flush symbols on the 27.2 KC relative to 24A446 beyond §A–C.

Until (1)+(2) (or equivalent), the net reading remains inference even though the deltas themselves are observed.

---

## 4. Grade

| Layer | Label |
|-------|-------|
| Function-level DART KC deltas (stubs + predicate insert) | **[O]** — FINDINGS §D + re-disasm / asm recount this session |
| SPTM-side retype hardening (§A–C) | **[O]** — out of G9 scope; cited as contrast |
| “No new DART-side retype invariant” (load-bearing CLAUDE / G9 claim) | **[I]** — still |
| GOT-helper **names** (GREY_AREAS promotion bar) | **open** — VA resolve ≠ symbolication |

`/tmp/kc24a` funcdiff artifacts are gone; that does not reopen the deltas — live KC + FINDINGS + `iodartfamily.text.asm` reconfirm them.

---

VERDICT: I — CLOSED-as-inference (DART deltas = config/predicate plumbing [O]; “no DART retype invariant” remains [I] until stub GOT + `0x993f830` named/classified)
