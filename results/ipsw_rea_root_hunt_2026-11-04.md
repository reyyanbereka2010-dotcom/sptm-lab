# IPSW + diff + REA root hunt (fresh, not ledger-driven)

**Device:** iPhone14,6, 24A446  
**Inputs [O]:** `vuln-27.0.1.ipsw`, `iPhone14,6_27.2_24B119_Restore.ipsw`,  
`kernel-24A446.decompressed` vs `kernel-24B119.decompressed`,  
`sptm.t8110.release` (24A446 + 24B5099f beta tree), 27.2 advisory snapshot.

**Method:** `patch_hunt.py`, `semdiff.py`, kernel cstring delta, raw SPTM strings,  
REA Ghidra on 24A446 SPTM (`open_binary` + `procedure_info` / `analyze_function`),  
on-device probes where harness already exists.

---

## 1. What the IPSW diffs say is *actually* fixed on 27.2 (candidate root paths on 24A446)

| Source | Finding [O] | Root implication |
|--------|-------------|------------------|
| **SPTM strings** 24A446 vs 24B5099f | Beta adds `VIOLATION_T8110_DART_UNGANG_GAPF_RACE`, `verify-gmmu-tlbis-at-sync`, `Failed to verify TLBI`, Dekker lock timeouts, `refcnt` verify strings | **Firmware TOCTOU / IOMMU** class is real on 24A446; 27.2 adds detection + hardening — still the strongest *designed* kernel-touch path |
| **REA** `0xfffffff0270e8d9c` | `sptm_retype` body **2440 bytes**, 137 blocks [O Ghidra] | Same entry as lab pins; decompile available in session evidence |
| **IOSurface** semdiff | **9** semantic functions; CVE-shaped gate at `0xfffffff009c5c1c0`: walks `[client+0x188]` helper list, compares to request [O capstone] | **112477** race target is **helper3 readiness**, not generic churn |
| **AppleFSCompressionTypeZlib** | **15** semantic changes; kext tiny (59→58 funcs) | **113910** leak class; 27.2 adds validation (incl. produce-vs-expected class) — **read**, not write |
| **IOMobileGraphicsFamily-DCP** | **134** semantic changes | **112459** IMF/DCP race surface — large patch, not yet matched to one selector |
| **AppleH11ANEInterface** | **4645** semantic func churn (version skew noise) | Hard to diff-mining; advisory write claim needs *behavior* test, not func count |
| **Kernel cstrings** B119 only | Many **AVE** “out of range” strings incl. **`number of temporal layers (prop) is out of range`**; ANE **split text section** / SECURE mode strings | **Untested on device:** IOKit AVE property path vs VT; ANE **split-text-section** registration errors (new logging in B119) |

**Surgical kext list (≤12 changed funcs)** from fresh `patch_hunt` — mostly USB/disk/audio drivers, **no obvious app→kernel write** smoking gun.

---

## 2. Live device tests (this session) — untested or re-run without trusting old logs

| Command | Result [O] | Root? |
|---------|------------|-------|
| `iosclirace secs=20 … sel17=42` | 1677 churn cycles, **267× sel17 async**, ok=197, **err=70** (68 “other”, 2 BadArgument), **no panic** | **112477** not triggered in window; heavy surface churn |
| `iosclirace double secs=15` | 723 double-close cycles, **808 successful closes**, no panic | Double-close race **did not crash kernel** in 15s |
| `fuzzsvc … IOMobileFramebuffer AppleCLCD2` | Many selectors return **0** or **0xe00002bc**; sel **15** → **NotOpen** with si=2 | **112459** surface **reachable**; needs **exact struct** from KC table (not generic fuzz) |
| `fuzzsvc … H1xANELoadBalancer` | (prior in session) sel 1/10 only | No kernel write signal |

**Not run this pass (needs new harness):** IMF sel-15/20 shaped calls, ANE split-section selectors, WebKit CVEs (no in-app browser exploit).

---

## 3. Root paths ranked from *artifacts*, not repo narrative

### Tier 1 — Still the only path with a documented kernel **write** gadget at the end

1. **SPTM 24A446 firmware TOCTOU** → stale DART read → kernel PTE write → ucred  
   - **Evidence:** SPTM strings + REA retype body; 27.2 beta strings show what got fixed.  
   - **Gap:** Device campaigns still don’t show PT-shaped DMA read (separate from this doc).

### Tier 2 — 27.2 CVEs on 24A446 (IPSW/advisory), need **weaponization**

2. **IOSurface 112477** — helper3 gate at `+0x188` [O semdiff]; **`iosclirace` did not panic** under aggressive sel17 storm [O device].  
3. **IMF 112459** — DCP kext churn [O]; **IMF UC responds** on many sels [O fuzzsvc]; needs **table-accurate** race, not fuzzsvc.  
4. **113910 decmpfs** — zlib kext semdiff [O]; live leak still **read-only** [O device repeat earlier].  
5. **Kernel 112474/507/514/517/679** — high advisory score; **stripped kernel**, no localized app API [O patch_hunt].  
6. **ANE 84494/112696** — advisory “write kernel”; **func churn useless**; need **`anefuzz`** + optional **split-text** stress (new B119 strings) [I untested].

### Tier 3 — Userspace / daemon (root only via long chain)

7. **CoreGraphics / WebKit / Spotlight** entries in advisory — **not kernel write**; WebKit needs browser entry; Spotlight 2022-26704 is **privilege** not kernel patch.  
8. **Userspace setuid / XPC / DVT** — denied on device [O prior offbook run].

---

## 4. Concrete next tests (IPSW-driven, not doc-driven)

1. **IMF:** Decode `IOMobileFramebufferUserClient` table from **24A446 KC** (same method as ANE map), device **`IOConnectCallMethod` exact sizes** for sel **15/20/23** (fuzzsvc already shows activity).  
2. **IOSurface 112477:** Tune **`iosclirace`** to hit **`helper3` not-ready** path (gate at `+0x150` call + `+0x188` list) — may need **sync sel** other than 17; compare to disasm at `0xfffffff009c5c1c0`.  
3. **ANE:** Fuzz **`prepareKernelSplitSections` / split text** error paths implied by B119 strings (host clue); device **`anefuzz`** after install.  
4. **SPTM:** REA/decompile **patched** `sptm_retype` on **24B5099f** `sptm.t8110.release` and diff to 24A446 evidence (compare_functions needs two analyze_function evidence IDs).  
5. **CG-SEC:** Extract **CoreGraphics** from `iPhone14,6_27.2_24B119_Restore.ipsw` dyld shared cache; diff **`CG-SEC-*`** vs 24A446 for second userspace crash oracle (112610 / 187882136 class).

---

## 5. Bottom line [I]

From **IPSW + kernel/SPTM diffs + REA + today’s device runs**:

- **No new kernel-write primitive** fell out of the diff.  
- **Best kernel-root story remains SPTM/IOMMU on 24A446**, backed by **beta SPTM strings** (UNGANG, verify TLBI, Dekker).  
- **Best *unweaponized* 1-days** to keep testing: **IOSurface helper3 (112477)** and **IMF/DCP (112459)** with **exact selector shapes**, not generic fuzz.  
- **Heavy `iosclirace` did not crash the phone** — so either the race needs a narrower trigger, or 24A446 is harder than “churn until panic.”

Evidence files: this doc, `results/iosclirace_fresh_2026-11-04.txt`, `/tmp/patch_hunt_fresh.json`, REA evidence on SPTM retype (session closed).
