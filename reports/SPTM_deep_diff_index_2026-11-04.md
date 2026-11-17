# Exhaustive firmware diff index (SPTM / TXM / DT)

**Generated:** 2026-11-04 · Tooling: `lab/firmware_deep_diff.py`, `lab/run_deep_firmware_diff.sh`

This pass captures **byte-level segments/sections**, **every asymmetric ASCII string ≥4**,
**2,775+ cstring relocations**, **13k+ `__TEXT_EXEC` diff runs**, **DT prop JSON**, and **TXM strings**.

All machine-readable artifacts live under [`results/deep_diff/`](../results/deep_diff/).

---

## Quick matrix (SPTM Mach-O)

| Pair | Size delta | Diff bytes (same size) | Exec diff | Asymmetric strings (old/new) | UUID changed |
|------|------------|------------------------|-----------|------------------------------|--------------|
| **27.0.1 → 27.3** | +16,384 | n/a | **299,774 B** / 13,547 runs | 63 / **138** | yes |
| **27.0.1 → 27.2 rel** | +16,384 | n/a | **311,339 B** | 54 / 121 | yes |
| **27.2 rel → 27.3** | 0 | **347,673** | **270,088 B** / 13,216 runs | 16 / 24 | yes |
| **27.2 β pin → 27.2 rel** | 0 | 275,953 | (see SUMMARY) | small | yes |

**Unchanged across all pairs [O]:** `__BOOTDATA`, `__LAST`, `__LINKEDIT` — **identical sha256**.

**Smallest code/data nits [O]:**

| Section | Typical diff |
|---------|----------------|
| `__DATA` / `__auth_ptr` | **6 bytes** (27.2↔27.3 and 27.0.1↔27.3) |
| `__TEXT` / `__chain_starts` | **1 byte** (27.0.1 vs newer) |
| `__TEXT_EXEC` / `__exc` | **9 bytes** (27.0.1 vs 27.2+) |

---

## IM4P compressed sizes (IPSW zip) [O]

| Build | DeviceTree.d49ap | sptm.t8110 | txm.iphoneos |
|-------|------------------|------------|--------------|
| 27.0.1 / 24A446 | 48,319 | 199,960 | 223,884 |
| 27.2 rel / 24B119 | 48,315 | 202,750 | 224,174 |
| 27.3 β / 24C5037i | 48,323 | **203,350** | 224,213 |

SPTM IM4P grows **~3.4 KiB** 27.0.1→27.2 and **+600 B** 27.2→27.3.

---

## 27.0.1 → 27.3: every *semantic* string add (not code junk)

Full list: `results/deep_diff/sptm_27.0.1_vs_27.3/strings_only_new.txt` (138 lines; ~98 are ≤8 char **code fragments**).

**Violations / API [O]:**

- `VIOLATION_T8110_DART_UNGANG_GAPF_RACE`
- `VIOLATION_NVME_ILLEGAL_HIBERNATION_QUEUE_LATCH`
- `SPTM_FUNCTIONID_REMAP_REGION_RNX`
- `sptm_prepare_region_for_remapping`, `sptm_remap_region_rnx`
- `target_papt.start`, `target_papt.num_mappings`

**Retype / IOMMU / UAT [O]:**

- `iommu_read_refcnt` (symbol + format strings)
- `uat_dekker_gate_lock`, `uat_dekkerlock_lock`, `uat_sync_outer_tlb_sapt_flush`
- `verify-gmmu-tlbis-at-sync`, `gmmu-tlbi-verification-reg`, `gmmu-tlbi-verification-bit`

**DART / GAPF / hib [O]:**

- `(&dart_gapf_ungang_map[state->gapf_ungang_map_index].lock)`
- `sptm_t8110dart_skip_disable_clock_protection_write`
- `enforce_no_hib_latch`, `hib_header_copy->handoffPageCount < HIB_HANDOFF_PAGECOUNT_LIMIT`

**Guest / VM (new prose, hunt-worthy) [O]:**

- `sptm_allow_vm_isa_internal_guests`
- `sptm_is_iuou_or_iuos_device`
- `internal-use-only-unit`

**Removed vs 27.0.1 [O]:** leaf PTE flag diagnostic (see `format_strings_only_old.txt`).

**Format strings added:** 15 lines in `format_strings_only_new.txt` (Dekker timeouts, TLBI verify, PAPT alias, iommu_read_refcnt on retype log line).

**CString relayout [O]:** **2,875** strings identical text but **different file offset** (`strings_offset_moved.json`) — mostly panic template / register dump lines shifting with `__TEXT` growth.

---

## 27.2 rel → 27.3: smallest semantic delta

Only **24** asymmetric strings; **unique to 27.3** among them:

- `SPTM_FUNCTIONID_REMAP_REGION_RNX` + prepare/remap + PAPT diagnostics (3 format strings)
- Build string + Xcode path rotation (3 `/Library/Caches/...` paths)
- Remainder: **12** short arm64 literal fragments (e.g. `@9H2`, `8kA3`)

**No new `VIOLATION_*` name** 27.2→27.3 [O].

Full exec run list: `results/deep_diff/sptm_27.2_vs_27.3/text_exec_diff_runs.json` (**13,216** runs).

---

## DeviceTree (27.2 vs 27.3, re-parsed paths)

**Trustworthy knob compare** uses re-parsed `lab/dt/27.2/dtree.dtree.json` (path fix) vs `lab/dt/27.3/`.

### `/device-tree/arm-io/sgx` [O]

| Property | 27.2 | 27.3 β |
|----------|------|--------|
| `verify-gmmu-tlbis-at-sync` | `1` | **removed** |
| `gmmu-tlbi-verification-reg` | `0x204017038` | **removed** |
| `gmmu-tlbi-verification-bit` | `16` | **removed** |

SPTM **still contains** verify-gmmu strings in 27.3 firmware — **DT opt-in block dropped on sgx** [O].

### Dart nodes [O]

`dt_prop_changes.json` records **19** `dart-*` paths with prop churn — largely **parser/path normalization** (per-node `dart-options`, DAPF instances, `error-reflector`, etc. now appear on dart nodes). Security-relevant **removals**:

- `dart-usb`, `dart-sio`: **`allow-subpage-mapping` removed**
- Several darts: **`iomd-cache-size` / `iomd-cache-ttl` removed**
- `dart-jpeg0/1`: **`dead-mappings` removed**

Full JSON: `results/deep_diff/dt_27.2_vs_27.3/dt_prop_changes.json` (**thousands** of non-dart `chosen` keys differ — manifest/boot noise; filter by path prefix for dart/sgx).

---

## TXM (27.0.1 → 27.3)

Decompressed size **unchanged** (557,088 B). **String delta small** — see `results/deep_diff/txm_27.0.1_vs_27.3/SUMMARY.md`:

- Version: `TrustedExecutionMonitor_Guarded-217.0.2` → `217.60.2`
- Image4 module strings / plist `<string>27.3</string>`, build `27A225b`

No new `VIOLATION_*` in TXM asymmetric list [O].

---

## Vuln-relevant read (from smallest changes)

| Change | Size | Hunt note **[I]** |
|--------|------|-------------------|
| `REMAP_REGION_RNX` API | 1 FUNCTIONID + 2 fn names | New syscall surface on 27.3 only |
| `__auth_ptr` 6 B | tiny | PAC pointer table — worth pin if matching imports |
| `allow-subpage-mapping` DT drop | usb/sio | May change DART mapping granularity assumptions |
| sgx TLBI DT props removed | 3 props | Behavior vs 27.2 **undefined** without device read |
| `internal-use-only-unit` / IUOS strings | new | New VM/guest policy path in SPTM |
| 13k exec micro-runs | sub-0x30 B many | Mostly basic block reorder; largest hunks **0x200–0xfc8** B |

---

## Regenerate everything

```sh
sh lab/run_deep_firmware_diff.sh
```

Per-pair summaries: `results/deep_diff/<pair>/SUMMARY.md`.
