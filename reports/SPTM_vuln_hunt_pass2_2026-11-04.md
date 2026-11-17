# SPTM vulnerability hunt — pass 2 (2026-11-04)

**Scope:** Offline strings + Mach-O byte compare + Ghidra/REA on `sptm_24C5037i.bin` (27.3 beta
24C5037i). Labels: **[O]** observed · **[I]** inferred hypothesis · **[D]** not exercised.

**Bottom line:** No new **proven** vulnerability. The highest-value **new** attack surface remains
**27.3-only `REMAP_REGION_RNX`**. On **24A446**, the documented **retype / IOMMU TOCTOU** story is
unchanged by 27.3 firmware work. Several **secondary** hunts are sharpened below.

---

## 1. Regression scan (27.2 release → 27.3 beta)

| Check | Result |
|-------|--------|
| New / removed `VIOLATION_*` names | **None** [O] |
| New / removed `RACE_*`-class monitor strings | **None** (set unchanged) [O] |
| `UNGANG_GAPF_RACE`, `iommu_read_refcnt`, Dekker, TLBI strings | **Present on both** [O] |
| `unmap_drain` @ VA `0xfffffff0270ad8f0` (64 B) | **24B119 == 24C5037i** [O] |
| `gate_helper` @ VA `0xfffffff0270b0eb8` (64 B) | **24B119 == 24C5037i** [O] |
| `sptm_retype` @ VA `0xfffffff0270e96f8` (64 B) | **Differs** 24B119 vs 24C5037i [O] |
| Removed PTE leaf-flag diagnostic (dart) | One format string dropped [O] — not a `VIOLATION_*` removal |

**[I]** 27.3 beta is **not** a rollback of 27.2 retype legs at the pinned drain/gate sites; retype
body still **recompiled** (270 KiB `__TEXT_EXEC` delta vs 27.2).

---

## 2. Tier 0 — Lab device (24A446 / SPTM-820.0.22)

| Hunt | Status |
|------|--------|
| Retype TOCTOU (missing drain / refcnt / Dekker / TLBI verify) | **Still the primary real bug class** [O from prior pins] |
| User-anon frame → PT page recycling (Metal `noCopy` campaign) | **Falsified as reachability** on 24A446 [O device] — stale DART read observed, PT recycle not |
| VideoToolbox / AVE / purgeable §4B routes | **Closed** on measured paths [O device] |
| JPEG IOKit + stage C ent patches | **Armed**; blocked on operator campaign [D] |

No 27.3-only API on 24A446 until flash.

---

## 3. Tier 1 — 27.3 beta new surface (highest priority after flash)

### 3a. `SPTM_FUNCTIONID_REMAP_REGION_RNX` (selector **40** if dense 0..40) [I]

**[O]** Only new function-id string vs 27.2; handler symbols `sptm_prepare_region_for_remapping` /
`sptm_remap_region_rnx` in `__cstring`.

**[O]** Debug path **`FUN_fffffff0270b29ec`** references **both** handler names and the
`papt_start(%#llx), num_mappings(%u), flags(%#x)` log — shared **panic/diagnostic** gate (`mov w0,#0x19`), not the implementation.

**[I] Hypotheses (unchanged, now with code anchors):**

1. **Prepare → remap window** — XNU or SPTM internal state visible to DART between calls.
2. **`num_mappings` × 16K span** — integer / alignment edge vs `param_4 * 0x4000` patterns seen in PAPT code.
3. **Alias PAPT without primary** — new enforcement in **`FUN_fffffff0270d4fe0`** (bootstrap PAPT register); bypass would re-open DMA/view confusion.

**[D]** Decompile true dispatch targets for selector 40; map XNU `pmap`/IOMMU caller; fuzz flags on 27.3 device.

### 3b. PAPT alias registration — **`FUN_fffffff0270d4fe0`** [O Ghidra]

New/churned logic tied to 27.3 strings:

- `(range %s): no primary range found for requested alias at phys %p, size %u`
- `(range %s): reserved VA range must not have a physical address`

**[O]** Alias requests (`param_5` bit **9**) require an existing **non-alias** PAPT range covering
`[param_3, param_3 + param_4×0x4000)` (16K pages). Reserved-VA ranges cannot carry `param_3 != 0` when bit **10** set.

**[I]** Hunt angles:

- **Race** between primary registration and alias registration during boot or hot-plug (TOCTOU sibling, boot-time only unless XNU can add PAPT later).
- **Flag confusion** — bits 7 (allocate backward), 9 (alias), 10 (reserved VA); wrong combo accepted on a path that skips `FUN_fffffff0270d4fe0`.
- **Overlap logic review** — decompiler uses vectorized primary scan; worth manual audit for off-by-one at range boundaries **[I]**, not a finding.

Evidence: REA `procedure_pseudo_code` @ `0xfffffff0270d4fe0` → `ev_cd177ee0…`.

### 3c. Domain dispatch install — **`FUN_fffffff0270e2a44`** [O Ghidra]

Installs `(entry_point, permissions)` into per-domain tables; validates caller domain, optional
debug (`DAT+0x106040` bit 0x11), and **PAPT name** must match a registered range for non-kernel domains.

**[I]** If any domain can invoke this **without** going through normal XNU locks, or with a
**stale PAPT name pointer**, table slots could be corrupted — classic **IOMMU bootstrap** bug class;
needs caller trace and reachability from guest/XNU **[D]**.

---

## 4. Tier 2 — Configuration / monitor mismatches (not bugs by themselves)

### 4a. DT vs SPTM TLBI verify knobs

**[O]** 27.3 beta **boot DT** drops `verify-gmmu-tlbis-at-sync` (+ reg/bit) on `/arm-io/sgx` vs 27.2
(`reports/DT_knob_state_27.2_24B119_vs_27.3_beta_24C5037i.md`).

**[O]** **`FUN_fffffff0270afb68`** (UAT init) still **reads** `issue-gmmu-tlbis-at-retype` and
`verify-gmmu-tlbis-at-sync` from **`/arm-io/sgx`** and stores **`uat+0x80`**.

**[I]** If missing DT properties **default differently** on 27.3 hardware vs 27.2, **effective**
TLBI verify could widen or narrow the retype race window relative to DT-only analysis. Confirm on
27.3 beta device IODeviceTree **[D]**.

### 4b. Named race violations (monitor taxonomy)

Still present on 27.3 [O]: `VIOLATION_T8110_DART_UNGANG_GAPF_RACE`, `VIOLATION_T8110_DART_RACE`,
`VIOLATION_SART_CPU_RACE`, `VIOLATION_CPUTRACE_VA_RACE`, `VIOLATION_POSSIBLE_PENDING_TLBI`, etc.

**[I]** These are **detection labels**, not proof of exploitable windows on current builds.

---

## 5. Tier 3 — Large code churn (follow the bytes)

| Region | Note |
|--------|------|
| `__TEXT_EXEC` exec+`0x33c78` (~546 B) | Top diff run 27.2→27.3 [O]; capstone looked PTE-shaped [O prior] — correlate with remap/retype |
| `sptm_retype` / `iommu_refcnt` VAs | All three builds differ at entry [O] — **re-pin** before any patch plan on 27.3 |
| DART `t8110dart.c` build path string | Build UUID churn only [O] |

---

## 6. Explicit non-finds this pass

- **No** new violation enum entries 27.2→27.3 [O].
- **No** proof that 27.3 **weakens** 27.2 drain/gate machine code at pinned VAs [O].
- **No** remap handler entry VA pinned (dispatch still indirect) [O].
- **No** device measurements — all Ghidra/strings [O/I].

---

## 7. Recommended next work (priority order)

1. **[D] Ghidra:** finish selector-**40** dispatch → true `prepare`/`remap` functions; diff those bodies vs 27.2 `sptm_retype` hardening patterns.
2. **[D] Static:** xref `FUN_fffffff0270d4fe0` / `FUN_fffffff0270e2a44` from XNU kernelcache (24C5037i) once KC extracted.
3. **[D] Device (27.3 beta, operator go-ahead):** IODeviceTree sgx TLBI props; `sptm_core` tripwires + any future remap fuzz harness.
4. **[D] Device (24A446):** continue JPEG / §4B routes per BYPASS_DESIGN — unchanged by this pass.

---

## Evidence pointers

- Deep diff index: `reports/SPTM_deep_diff_index_2026-11-04.md`
- REA session notes: `results/rea/SPTM_REA_session_2026-11-04.md`
- REA evidence examples: `search_strings` remap `ev_4b5aefd8…`; `FUN_0d4fe0` `ev_cd177ee0…`; `FUN_0e2a44` `ev_a02ac32f…`
