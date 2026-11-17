# REA session — SPTM 27.3 beta (2026-11-04)

**Target [O]:** `results/sptm_firmware_extract/27.3_24C5037i/sptm_24C5037i.bin`  
SHA256 `caee8447264a644e31ea2e729dde3b1c74d19dc1ed547b29bfaa6b3d2ef2106e`

---

## REA environment

| Check | Result |
|-------|--------|
| `rea-agents@6.7.0 doctor --client cursor` | **Was:** MCP missing. **Fixed:** `rea setup --client cursor --yes` wrote `~/.cursor/mcp.json` with `npx -y rea-agents@6.7.0 mcp` |
| Ghidra / Hopper / Kuna | **Ghidra 12.1.4 OK** via `~/.cursor/mcp.json` env; **REA MCP live** after Cursor restart (2026-11-04) |
| Native decompiler | **`gradlew buildNatives`** + copy to `Ghidra/Features/Decompiler/os/mac_arm_64/decompile` (REA doctor path) |
| **`open_binary`** | **Done** — `sptm_24C5037i.bin`, provider Ghidra 12.1.4 |

---

## Evidence records (CLI, shipped-artifact)

| Operation | Evidence ID | Artifact |
|-----------|-------------|----------|
| `inspect-artifact` (Mach-O) | `ev_…` in `results/rea/evidence_sptm_24C5037i_inspect.json` | SPTM 27.3 |
| `inspect_rust_binary` | `ev_846d35cf…` | No `.dep-v0` [O] |
| `inspect_go_binary` | `ev_2a591da6…` | No Go build info [O] |
| `inspect-artifact` (IPSW) | root sha256 `54d438e1…` | **116** ZIP members, **119** occurrences [O] |

REA **next_probe** on Mach-O [O]: `open_binary` — **executed** (Ghidra headless session in Cursor).

---

## Capstone follow-up (`lab/sptm_capstone_remap.py`) [O/I]

**String VAs (image base `0xfffffff027004000`):**

| Symbol | File off | VA |
|--------|----------|-----|
| `sptm_remap_region_rnx` | `0x29d0` | `0xfffffff0270069d0` |
| `sptm_prepare_region_for_remapping` | `0x2d63` | `0xfffffff027006d63` |
| `SPTM_FUNCTIONID_REMAP_REGION_RNX` | `0x11ed0` | `0xfffffff027015ed0` |

**`__DATA_CONST` tagged pointer [O]:** file `0x1e738` = `0x0280000000011ed0` — low 32 bits **`0x11ed0`**, matching the **REMAP** function-id cstring offset (Mach-O **chain-style** metadata, not a raw VA).

**ADR/ADD xrefs from `__TEXT_EXEC` to those strings:** **0 hits [I]** with simple page scan — likely **indirect dispatch table** / authenticated loads (needs Ghidra `open_binary`).

**Top 27.2→27.3 diff hunk** at exec+`0x33c78` [O] — capstone shows **128-bit lane stores / halfword extracts** (`strh`, `stur q0`, `lsr` chains) consistent with **PTE / table entry packing**, not a function prologue.

---

## Relation to deep diff

Mechanical byte/string/section inventory: [`reports/SPTM_deep_diff_index_2026-11-04.md`](../reports/SPTM_deep_diff_index_2026-11-04.md) and `results/deep_diff/`.

---

## Recommended REA continuation (after Ghidra)

1. `open_binary` → `sptm_24C5037i.bin`, provider `ghidra`.
2. Search labels/strings `sptm_remap_region_rnx`, `sptm_prepare_region_for_remapping`.
3. Xref from `__DATA_CONST` `0x1e738` chain entry to **dispatch slot 40** (string order [O], not yet verified as dispatch index).
4. Decompile callers from XNU-side selector if symbol map available in kernelcache (separate RE pass).

---

## Ghidra follow-up (2026-11-04, post-restart) [O/I]

- **41** `SPTM_FUNCTIONID_*` strings [O]; **`SPTM_FUNCTIONID_REMAP_REGION_RNX`** is **last** in declaration order → **index 40** if IDs are dense 0..40 [I] (dispatch index not yet traced through `braa`/auth table).
- **Handler name strings** `sptm_remap_region_rnx` / `sptm_prepare_region_for_remapping`: only **code xref** into **`FUN_fffffff0270b29ec`** (panic/logging path with `mov w0,#0x19`, passes both names to `FUN_fffffff0270f4b38`) [O] — **not** proof those symbols label the real handler entrypoints.
- **API name table** near **`0xfffffff027022600`**: pairs of **name cstring** + **handler VA**; **`0xfffffff027015ed0`** (REMAP) xrefs from **`0xfffffff027022738`** [O]. Slot **40** handler pointer in the same blob still needs a clean struct decode (mixed padding/zeros in-table).
- **`FUN_fffffff0270afb68`** (UAT bootstrap, was `0270af4d4` on 24A446): reads **`issue-gmmu-tlbis-at-retype`** and **`verify-gmmu-tlbis-at-sync`** on **`/arm-io/sgx`**, stores **`uat+0x80`** [O] — firmware still contains TLBI verify **code/strings** on 27.3 beta even though **24C5037i DT** dropped sgx verify props [O from prior DT parse; **I** that runtime defaults differ if props absent].
- **Chained const** at **file `0x1e738`**: **`0x0280000000011ed0`** (low **`0x11ed0`** → REMAP cstring file offset) [O].

Evidence IDs (examples): `search_strings` remap → `ev_4b5aefd8…`; `FUN_0b29ec` instructions → `ev_85b34870…`; UAT init pseudocode → `ev_c1e5ba3f…`.

## Honest limits

- Remap **implementation** entry VA not pinned this pass — dispatch is indirect; **`FUN_0b29ec` is a gate/panic**, not the remap body.
- Capstone immediate `#0x28` scan over **decoded** instructions returned 0 (STIB/PAC / alignment may require raw opcode diff — see deep diff exec runs).
- IPSW REA graph not fully exported here (large JSON); re-run with `inspect-artifact` + `export_evidence_bundle` when MCP live.
