# SPTM vulnerability hunt — 27.0.1 (24A446) → 27.3 beta (24C5037i)

**Scope:** offline firmware diff + DT parse. Labels: **[O]** observed, **[I]** hypothesis, **[D]** not run.

**Artifacts:**

| Report | Pair |
|--------|------|
| `reports/SPTM_diff_27.0.1_24A446_vs_27.3_beta_24C5037i.md` | String/size diff |
| `reports/SPTM_analyze_27.0.1_vs_27.3_beta.md` | Segments, keywords, FUNCTIONID |
| `reports/SPTM_analyze_27.2_vs_27.3_beta.md` | 27.2→27.3 exec pins |
| `reports/SPTM_vuln_hunt_27.3_beta_2026-11-04.md` | 27.2→27.3 focus |
| `reports/DT_knob_state_27.2_24B119_vs_27.3_beta_24C5037i.md` | Boot DT TLBI knob |

**Tools added:** `lab/sptm_analyze_delta.py` (segment + exec runs + pins); `lab/sptm_ipsw_diff.py`
extended (RACE/FUNCTIONID sections, remap/papt keywords).

---

## Executive summary

1. **Your device (27.0.1 / SPTM-820.0.22)** is missing the entire **27.2 hardening package**
   and the **27.3 remap API** — the jump to 27.3 beta is **+16 KiB `__TEXT_EXEC`** and
   **two new violation names** vs 27.0.1, not a small patch.

2. **No proven new exploitable bug** in this pass. The best **new hunt targets** on 27.3+ are:
   - **`SPTM_FUNCTIONID_REMAP_REGION_RNX`** (41st ID, index **40** in first-seen string order [O])
   - **PAPT alias / `num_mappings` validation** (new diagnostics)
   - **DT vs SPTM mismatch:** TLBI verify **strings in SPTM**, **knobs gone from sgx DT** on 27.3 beta [O]

3. **Known retype TOCTOU** remains the anchor on **24A446**; 27.3 work does not replace
   device campaigns on 27.0.1.

---

## Delta vs 27.0.1 (what Apple added by 27.3 beta)

### Mach-O [O]

| Segment | 27.0.1 | 27.3 beta |
|---------|--------|-----------|
| Total size | 1,196,064 | 1,212,448 |
| `__TEXT_EXEC` vmsize | 393,216 | **409,600** (+16 KiB) |

Build: `SPTM-820.0.22` → `SPTM-820.60.12`.

### New violation names (only in 27.3) [O]

- `VIOLATION_T8110_DART_UNGANG_GAPF_RACE`
- `VIOLATION_NVME_ILLEGAL_HIBERNATION_QUEUE_LATCH`

(These appeared first in the **27.0.1→27.2** train; they are **still absent** on 24A446.)

### New monitor API (only in 27.3) [O]

- `SPTM_FUNCTIONID_REMAP_REGION_RNX`
- `sptm_prepare_region_for_remapping` / `sptm_remap_region_rnx`
- File offsets in 27.3 image: `0x29d0`, `0x2d63` (cstring)

### 27.2 fix legs present in 27.3 strings (absent on 27.0.1) [O]

- `iommu_read_refcnt` gate messages (retype path)
- UAT **Dekker** timeouts + lock symbols
- `verify-gmmu-tlbis-at-sync` / `gmmu-tlbi-verification-*` **firmware strings**
- UNGANG/GAPF clock-protection asserts

### Tier 1 hunt hypotheses (27.3 beta target) **[I]**

| ID | Surface | Angle |
|----|---------|--------|
| **H1** | `REMAP_REGION_RNX` | Prepare/remap **TOCTOU**; bad `num_mappings`; RNX vs actual PTE attrs |
| **H2** | Alias PAPT | Bypass “no primary range for alias” / reserved-VA checks |
| **H3** | UNGANG/GAPF | Same class as retype sibling; violation token now exists |
| **H4** | TLBI verify | SPTM code present, **sgx DT knobs removed** on 27.3 beta — grey fork [I], not "unclear": knobs gone ⇒ drain-verify moved/renamed (re-diff 27.3-beta DT + strings); knobs renamed ⇒ verification leg unchanged from 27.2. Decisive test: DT 24C5037i vs 24B119 sgx/dart diff — see G3 in `docs/GREY_AREAS.md` |
| **H5** | Hibernate latch | NVMe queue latch violation (boot/hib; low app-JB priority) |

### Tier 0 (24A446 — unchanged priority)

**SPTM-RETYPE-TOCTOU** with variant **W** (no boot DT drain knob) — see lab device evidence
in `CLAUDE.md`. None of the 27.3-only APIs exist on your current firmware.

---

## Delta vs 27.2 release (820.40.24 → 820.60.12)

See `reports/SPTM_analyze_27.2_vs_27.3_beta.md` [O]:

- Same violation **names**; **+1** FUNCTIONID (`REMAP_REGION_RNX` only).
- **`unmap_drain` / gate_helper** 32 B windows **unchanged** at pinned VAs.
- **`sptm_retype` / iommu_refcnt / retype gate** **recompiled** at same VAs.
- ~**270 KiB** of `__TEXT_EXEC` differs.

---

## Recommended next steps **[D]**

1. Ghidra headless: `sptm_24C5037i.bin`, decompile `sptm_remap_region_rnx` + dispatch slot **40**.
2. On 27.3 beta device (operator go-ahead): read live `sgx` DT properties — confirm TLBI knob state.
3. On **24A446** (current): continue §4B/JPEG/chain work; ignore REMAP until OS upgrade.

---

## Honest limits

- No decompile of remap/prepare in this session.
- FUNCTIONID index **40** is **string order**, not proven dispatch table index without RE.
- DT parse is boot `DeviceTree.d49ap` only; SecureDT SPTM props still not compared here.
