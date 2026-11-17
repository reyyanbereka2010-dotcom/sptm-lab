# IPSW kernel static hunt — 24A446 only (no diff)

**Input:** `lab/kc/kernel-24A446.decompressed` (from 27.0.1 IPSW, iPhone14,6 class KC).  
**Method:** Capstone disasm + existing lab scanners (same role as Ghidra RE, not a full Ghidra project). Ghidra is on PATH (`ghidraRun`); no headless kernel project in repo.

Label: **[O]** observed in this binary.

---

## 1. Strongest kernel **write** shape — ipc port request table

**Function:** `0xfffffff00a215050` (55 instructions, `com.apple.kernel`).

**Pattern [O]:** Same as duper-cves Site 2 on 17,5:

1. Load per-space table (`movk #0xb9dc`, `autda`, stride-16 index `ubfiz x11, x2, #4`).
2. **`cmp x11, x9` then `csel x10, xzr, x12, hi`** — bound check result goes to **x10** (equality compare only).
3. **`ldr x9, [x12]` / `str w11, [x12, #8]` / `str xzr, [x12]`** — memory ops use **x12**, which was **`table + index*16` without the csel guard**.

So on 24A446 the **vulnerable instruction layout is present in the shipped kernel**, not only in a diff story.

**Not proven:** that an app can pick a bad index on a live path (needs mach port / notification stress — no PoC in repo).

---

## 2. `copyin` → kernel destination audit

**Tool:** `lab/kc/copyin_dst.py` — 420 `copyin` call sites.

| Class | Count | Write risk |
|-------|-------|------------|
| STACK | 290 | low |
| REG / REGDEF | 117 | usually fixed buffers |
| **MEM** | **6** | user data copied to ptr loaded from memory — **review** |
| UNKNOWN | 7 | review |

MEM sites include `0xfffffff00a7377ac` (noted in STATUS 137), `0xfffffff00a7c76a4`, `0xfffffff00a7d01ec` (length/offset arithmetic before copy). **None triaged here to app + controllable write.**

---

## 3. IOHID caps-table (112515 class)

**Tool:** `lab/kc/iohid_caps_table_scan.py` on same KC.

- **4** lookup-shaped functions **without** idx≥count gate on 24A446 [O].
- Kernel **read/disclosure** class, not a direct “write anywhere” primitive.

---

## 4. App-openable kexts — automated store audit

**ANE (`AppleH11ANEInterface`):** `uc_flow_audit` — **0** stores past declared struct size [O] (matches prior close-out).

**JPEG / IOSurface / IMF:** audited elsewhere; no clean app→kernel write store found in-repo.

---

## 5. What this IPSW pass did **not** find

- No working PoC or single function labeled “root here.”
- Full **Ghidra** decompile of 67 MB KC not run (REA open timed out; headless project not scripted for XNU).
- **SPTM firmware** (`sptm_27.0.1.bin`) is a separate image — this pass is **XNU kernelcache only**.

---

## Plain takeaway

From **your 27.0.1 kernel alone**, the best **kernel memory write-shaped** code is still the **ipc port request-table free path at `0xfffffff00a215050`**. Everything else in this pass is either **read/leak**, **needs a privileged trigger**, or **already closed** on app-reachable surfaces.

**Done 2026-11-04:** BL xrefs = **13 sites / 8 functions**. Device `ipcfuzz` (correct notify IDs) = **4288/4288 SUCCESS**, **no abort**. See `results/ipc_port_device_20261104.md`. **Still not uid 0.**
