# SPTM vulnerability hunt — 27.2 release → 27.3 beta (24B119 vs 24C5037i)

**Inputs [O]:** `iPhone14,6_27.2_24B119_Restore.ipsw` vs `iPhone14,6_27.3_24C5037i_Restore.ipsw`,
extracted Mach-O `sptm.t8110.release` (1,212,448 B each). See
`reports/SPTM_diff_27.2_24B119_vs_27.3_beta_24C5037i.md` for the mechanical diff.

**Labels:** **[O]** observed in binaries · **[I]** inferred hunt hypothesis · **[D]** not exercised.

---

## Executive summary

| Finding | Assessment |
|---------|------------|
| **New `VIOLATION_*` / `RACE_*` names** | **None** [O] — same 236 `VIOLATION_*` and 28 `RACE_*` tokens both sides |
| **27.2 retype hardening legs** | **Still present** [O] — `iommu_read_refcnt`, `verify-gmmu-tlbis`, `issue-gmmu-tlbis-at-retype`, `UNGANG_GAPF_RACE`; `unmap_drain` + gate-helper **bytes unchanged** at pinned VAs |
| **Largest semantic delta** | **New SPTM API** `SPTM_FUNCTIONID_REMAP_REGION_RNX` + `sptm_prepare_region_for_remapping` / `sptm_remap_region_rnx` [O] — **absent on 24A446, 24B5099f, and 24B119** |
| **`__TEXT_EXEC`** | **~270 KiB** of 409 KiB segment differs [O] — includes **`sptm_retype` / `iommu_refcnt` / retype-gate** regions at fixed image VAs (refactor/recompile, not removal of 27.2 strings) |
| **TXM** | Version string only: `TrustedExecutionMonitor_Guarded-217.0.2` → `217.60.2` [O]; decompressed size identical (557,088 B) |
| **Proven new vuln** | **None** from strings/offline diff alone |

**For the lab iPhone (24A446 / SPTM-820.0.22):** the 27.3 beta work does **not** change the
exploit surface on-device until you flash 27.3. The **actionable new hunt** is the **PAPT/RNX
remap syscall path** on 27.3+ builds, plus continued monitoring of **UNGANG/GAPF** and
**retype** classes on vulnerable 27.0.1.

---

## What changed (security-relevant)

### 1. New remap syscall surface (27.3 only) — **Tier 1 hunt**

**[O] Only in 24C5037i:**

- `SPTM_FUNCTIONID_REMAP_REGION_RNX` (41st function-id string; 40 on 27.2)
- `sptm_prepare_region_for_remapping`
- `sptm_remap_region_rnx`
- Diagnostics: `target_papt.start`, `target_papt.num_mappings`, `papt_start(%#llx), num_mappings(%u), flags(%#x)`
- `(range %s): no primary range found for requested alias at phys %p, size %u`
- `(range %s): reserved VA range must not have a physical address`

**[O] Already on 27.2 (unchanged names):** extensive PAPT/alias/DART-remap validation,
`VIOLATION_T8110_DART_INVALID_PTE_REMAP`, `allow-pte-remap`, `Attempted to update PAPT
permissions outside of a retype() operation`, `sptm_bootstrap_validate_alias_ranges`.

**[I] Hypothesis classes (not confirmed bugs):**

1. **Prepare/remap TOCTOU** — window between `sptm_prepare_region_for_remapping` and
   `sptm_remap_region_rnx` where XNU or a DART consumer sees mixed old/new RNX attributes
   (sibling narrative to retype TOCTOU, but on **explicit remap** instead of frame retype).
2. **`num_mappings` / size validation** — caller-supplied mapping count vs physical span;
   classic off-by-one or integer wrap → PT corruption **if** checks are incomplete.
3. **Alias-without-primary** — new error text implies a failure mode Apple just classified;
   bypass might yield **alias PAPT** views that disagree with primary range (compare
   existing `VIOLATION_INVALID_PAPT_RANGE` / alias mismatch strings).
4. **Reserved VA + physical address** — if enforcement is late, transient **PA-backed
   reserved VA** could widen DMA or kernel introspection windows.

**[D] Next offline steps:** Ghidra/headless on `sptm_24C5037i.bin` — locate dispatch for
`REMAP_REGION_RNX`, decompile prepare+remap, map to XNU caller (likely pmap/IOKit path).
**[D] Device:** only after explicit go-ahead on 27.3 beta; tripwires unchanged
(`sptm_core.py --scan-logs` patterns still apply).

### 2. Retype / IOMMU refcount path — **refactored, not reverted**

**[O]** At image VAs carried forward from the 27.2 analysis (`__TEXT_EXEC` vm
`0xfffffff027098000`):

| Site | VA | 64 B @ VA identical 24B119 vs 24C5037i |
|------|-----|----------------------------------------|
| `unmap_drain` (27.2 new) | `0xfffffff0270ad8f0` | **yes** |
| Gate helper (27.2 new) | `0xfffffff0270b0eb8` | **yes** |
| `sptm_retype` entry (27.2) | `0xfffffff0270e96f8` | **no** (full rewrite at offset) |
| `iommu_refcnt_add` region | `0xfffffff0270e0884` | **no** |
| Retype eligibility gate | `0xfffffff0270dd084` | **no** |

**[I]** Apple recompiled/restructured retype/refcnt/gate logic in **820.60.12** while
keeping the **same monitor vocabulary**. That is consistent with **follow-on hardening or
layout change**, not with rolling back the 27.2 legs. **Regression hunting** on 27.3 beta
requires **re-pinning** entry points (old file offsets are not safe for patch planning).

**[I] On 24A446:** primary bug remains **missing** these legs entirely — 27.3 diff does not
reduce urgency of the known TOCTOU story on 27.0.1.

### 3. DART / GAPF diagnostics — minor string churn

**[O] Removed from 27.2 → 27.3 only:**

- `%s: dart %p (%s:%u): SID %u leaf page table flags present in level %hhu page table entry %#zx: 0x%016llx`

**[O] UNGANG/GAPF/clock-protection strings** remain; `VIOLATION_T8110_DART_UNGANG_GAPF_RACE`
still present both builds.

**[I]** One fewer PTE-flag assert path may mean **relocated checks** or **stricter early
reject** — worth correlating with the largest `__TEXT_EXEC` diff runs (top blobs ~0x200–0x550
bytes around exec+`0x33c78`, `0x340ac`, `0x4c58e`) in a future disassembly pass.

### 4. TXM — version bump only

**[O]** `txm.iphoneos.release` same size; string delta is essentially build identity
(`217.0.2` → `217.60.2`). No new `VIOLATION_*` surfaced in TXM strings (same outcome as
27.0.1→27.2 hunt).

### 5. DeviceTree (boot DT in IPSW)

**[O]** Raw `DeviceTree.d49ap.im4p` payloads are **same length** (243,828 B). Quick substring
scan did **not** find property name blobs for `issue-gmmu-tlbis-at-retype`,
`verify-gmmu-tlbis-at-sync`, `allow-pte-remap`, or `relaxed-rw-protections` inside the
**extracted IM4P payload** (properties may be nested/zlib elsewhere — use
`lab/parse_devicetree.py` on decoded dtre for a authoritative 27.3 knob audit **[D]**).

---

## Tiered hunt list (27.3-focused)

| Tier | Target | Why now | Status |
|------|--------|---------|--------|
| **0** | SPTM retype TOCTOU on **24A446** | Pre-27.2 window | Documented; device campaign ongoing |
| **1a** | **`REMAP_REGION_RNX` + alias PAPT** | Only appears in **820.60.12** | **New** — highest priority on 27.3 |
| **1b** | UNGANG/GAPF race | Same violation name; exec changed | Re-validate on 27.3 after re-pin |
| **2** | Existing `RACE_*` tokens (PS_WR_DIS, CPUTRACE_VA_RACE, …) | Unchanged roster | Still valid on 24A446 |
| **3** | Hibernate NVMe latch | No new strings in this delta | Unchanged priority |

---

## Artifacts

| Path | Role |
|------|------|
| `results/sptm_firmware_extract/27.3_24C5037i/sptm_24B119.bin` | 27.2 release SPTM Mach-O |
| `results/sptm_firmware_extract/27.3_24C5037i/sptm_24C5037i.bin` | 27.3 beta SPTM Mach-O |
| `reports/SPTM_diff_27.2_24B119_vs_27.3_beta_24C5037i.md` | Auto string/size diff |
| `lab/sptm_ipsw_diff.py` | Regenerate diffs |

---

## Honest limits

- No Ghidra decompile of `sptm_remap_region_rnx` in this pass — hypotheses **[I]** only.
- Byte change at fixed **VAs** does not prove semantic regression without disassembly.
- **No claim** that 27.3 reintroduces the 24A446 retype TOCTOU; **24A446 remains vulnerable**
  to the **820.0.22** design regardless of 27.3 beta.
