# Most interesting changes — session 2026-11-04

Condensed changelog for tooling, app, on-device work, and IPSW-grounded
shading analysis. Evidence files are under `results/` unless noted.

---

## On-device (MiPhone · iPhone14,6 · 24A446) **[O]**

| Result | Meaning |
|--------|---------|
| **`qltest`** oracle + control PDFs pushed | Oracle → **5** new `QuickLookUIExtension` crashes; control → **0** (CVE-2026-112611 live) |
| **`selftest` 14/14** | In-app SSH bridge healthy |
| **`race 4×2 noCopy`** | Real AGX blit, **12/12 canary**, **0** structured PTE hits (SPTM path unchanged) |
| **`shading fm12 1 3` → SURVIVED** | First **completed** in-process Type-5 harness draw with OOB plumbing (marker-count / bound recipe) |
| **`fm21 0x1000 3`** | **`fpoff=0`**, fault at **`0x102c`** (= planted base + 0x2c) — span-write address identity confirmed on device |
| **Stage B magic OK; kread still stub** | No real kernel read (`0xff` fill) until exploit core / stage C lands |

Logs: `results/authorized_campaign_2026-11-04.txt`, `results/shading_survival_2026-11-04.txt`

---

## IPSW / CoreGraphics (not repo lore) **[O]**

Fresh extract from **`vuln-27.0.1.ipsw`** and **`iPhone14,6_27.2_24B119_Restore.ipsw`**:

- **24A446:** no `CG-SEC-187882049` string; **`_CGPDFShadingType5Init`** has **no** `cmp #4` / `range_dim == nc` gate.
- **24B119:** gate at init **`cmp x9,#4`** then **`cmp x10,x9`** → log *range dimension does not match color space*.
- **Draw path (24A446):** `str wzr,[x22,#0xc]` @ **`0x183d748e4`**, record read @ **`0x183d74950`**, loop bound from **`mesh+0x48`**, exit **`cmp x28,x8` / `b.ne`**.

Detail: `results/cg_ipsw_reverify_2026-11-04.txt` (also confirms prior `cg_fixdiff_verified` claims).

---

## Bug fixes & tooling

### Shading harness (high impact)

- **`fpOff` 0xbe0 → 0x970** in `JBApp/SSHServer.swift` for **`fm21` / `fmw` / `fmx` / `fmr` / `fm16`**. Wrong offset mis-planted the fake mesh (FRAME looked like all **1.0**, faults at **`0x3ff…0030`**). Live draw uses **`leak − 0x970`** (`fpoff=0` in traps).
- **`lab/gen_shading_pdf.py`** — host-side Type-5 oracle/control PDFs (mirrors `ShadingSelftest`); Python 3.9-safe typing. Outputs in `results/shading_pdfs/`.
- **`lab/dsc_disasm.py`** — fixed to disassemble from **IPSW-extracted `CoreGraphics`** (`/tmp/cg_ipsw_verify/24A446/CG/CoreGraphics`), not broken DSC header walk. Env override: **`SPBY_CG`**.

### Remote / jailbreak driver

- **`lab/spby_remote.py`** — SSH port **2224** (aligned with app); use **`--host 127.0.0.1`** with USB `iproxy`.
- **`sptm_jb.py`** — pymobiledevice3 async compat (`asyncio.run` for lockdown/USB paths).
- **`lab/kread_probe.py`** — documents stage B vs stub kread (added earlier in sprint).

### Lab battery

- **`lab/run_lab.sh`** — **7 steps**: verify inputs → model tests → kc_offsets → parser robustness → exploit py_compile + host tests → **Swift/Python core parity** → synthetic sim → `results/sptm-toctou-results.json`. Exit **0** on 2026-11-04 (step 6 parity OK when `swiftc` available).

### App / UX (earlier in same effort batch)

- Dark **lab console** theme, tabbed **`ContentView`**, **`AgentSnapshot`**, verbose **`AppLog`** → `Documents/spby_journal.log` + Campaign journal.
- **`ExploitCore` / `race`** — richer per-trial logging, wide readout keys, trace tail in SSH output.

---

## What is *not* fixed / honest limits

| Item | Status |
|------|--------|
| **SPTM TOCTOU hit / root** | Not achieved; `race` still all-canary |
| **Real kernel read** | Stub; stage C blocked on exploit core |
| **Shading “full primitive”** | **`fm12` SURVIVED** is progress; **`fm21`/`fmw` probe** still faults on read/clobber — next is record encoding + survival, not more `qltest` |
| **`dsc_disasm` without IPSW extract** | Needs CG dylib at default path or **`SPBY_CG`** |
| **In-process `shading` default bound** | Some modes still default **`0x101`**; IPSW shows loop needs **`bound ≥ 3`** — prefer **`fm12 1 3`** or explicit **`3`** |

---

## Quick commands (copy-paste)

```sh
# Lab
./lab/run_lab.sh

# Host PDFs → device
python3 lab/gen_shading_pdf.py 136 results/shading_pdfs/crash_shading_type5.pdf
python3 lab/spby_remote.py --host 127.0.0.1 push results/shading_pdfs/crash_shading_type5.pdf crash_shading_type5.pdf

# Disasm from IPSW CG (after ipsw extract; see cg_ipsw_reverify)
python3 lab/dsc_disasm.py 0x183d748e0 0x80

# Device (iproxy 2224 + app running)
python3 lab/spby_remote.py --host 127.0.0.1 run "shading fm12 1 3"
python3 lab/spby_remote.py --host 127.0.0.1 run "qltest control_shading_type5.pdf crash_shading_type5.pdf"
```

---

## Related prior artifacts (context)

- OOP oracle write-up: `results/cg_shading_oop_crash_2026-10-29.txt`
- Controlled-write journal: `results/cg_shading_controlled_write_2026-11-02.md`
- IPSW diff (earlier): `results/cg_fixdiff_verified_2026-10-29.txt`
