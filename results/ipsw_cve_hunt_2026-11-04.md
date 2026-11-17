# IPSW + iOS 27.2 CVE hunt — 2026-11-04

**Target:** iPhone14,6, **24A446 (27.0.1)** — every CVE fixed in **27.2** is present until you patch.

**Sources [O]:** on-disk IPSWs (`vuln-27.0.1.ipsw`, `iPhone14,6_27.2_24B119_Restore.ipsw`), kernelcaches `lab/kc/kernel-24A446.decompressed` vs `kernel-24B119.decompressed`, DSC extract `/tmp/cg_ipsw_verify/{24A446,24B119}/CG/CoreGraphics`, Apple advisory snapshot `reports/apple_ios_27.2_security_content.snapshot.txt` (from [support.apple.com/149230](https://support.apple.com/en-us/149230)).

**Tooling added:** `lab/ipsw_advisory_rank.py` → ranked JSON `results/ios27.2_cve_rank.json`.

---

## 1. Advisory landscape (27.2)

- **138 CVE IDs** parsed from the official 27.2 page (Tenable and others cite ~163 including WebKit bugzilla-only rows).
- **27.0.1 (24A446)** shipped with **no published CVE list** on Apple’s releases page; **27.2 is the first bulk disclosure** for this generation — good 1-day window on your phone.
- **SPTM/DART/GMMU retype hardening** still has **no CVE** in the advisory (`reports/IOS27.2_advisory_crossref.md`) — that remains your uncredited, IPSW-diff-only finding (V1).

Regenerate priority list:

```sh
python3 lab/ipsw_advisory_rank.py reports/apple_ios_27.2_security_content.snapshot.txt --min-score 50 --json results/ios27.2_cve_rank.json
```

---

## 2. What you can *use* on 24A446 (honest tiers)

### Tier A — already live in this lab **[O device or IPSW]**

| CVE | Component | Why it matters | Lab status |
|-----|-----------|----------------|------------|
| **CVE-2026-112611** | CoreGraphics PDF shading | OOB write; crashes **QuickLookUIExtension** | **Live** — `qltest` 5/5 vs control 0; 24A446 lacks `CG-SEC-187882049` + init gate **[O IPSW]** |
| **CVE-2026-113910** | Compression / decmpfs | Kernel heap **disclosure** to userspace | **Verified read-side leak** on device; 24B119 adds produce-count assert **[O]** |
| **CVE-2026-112706** | CoreMedia / launchd XPC | Cross-sandbox **descriptor** primitive | Confirmed; not uid 0 alone |
| **CVE-2026-112477** | IOSurface | App race → kernel corruption | **UAF reproduced** on device; weaponisation closed (type-segregated zones) **[O]** |
| **CVE-2026-112621** | LinkPresentation | Animated HEIC OOB write | PoC reviewed; path separate from shading |

### Tier B — unfixed on 24A446, IPSW patch fingerprint found, **not** yet a chain **[O IPSW / partial RE]**

| CVE | IPSW / KC signal | Suggested next step |
|-----|------------------|---------------------|
| **CVE-2026-112610** | CoreGraphics PDF (sibling of 112611) | Diff `CoreGraphics` between builds; hunt bounds checks near PDF parsers |
| **CG cmap (no separate CVE in strings)** | **New in 24B119 only:** `CG-SEC-187882136` (used-cmap dimension mismatch) | Second system-renderer vector — extend `qltest` / PDF seeds (Cinder `cmap_probe` was negative for old vehicle) |
| **AVE / NTL** | New KC string: `number of temporal layers (prop) is out of range` + `AVE_HEVC_CheckVPSExtBounds` | Confirms 27.2 added **property-level** validation; on 24A446 VT readback pinned NTL=1 — need **IOKit AVE path**, not VT property alone |
| **CVE-2026-84494 / 112696** | ANE kext large churn in beta diff | App-reachable ANE client; advisory claims kernel **write** — worth selector audit (parallel to JPEG) |
| **CVE-2026-112459** | DCP / IOMobileFramebuffer race | You already open DCP from container — race harness similar to IOSurface |
| **CVE-2026-112479** | USB OOB **read** | Needs **malicious USB device** — poor fit for app-only model |
| **Kernel CVE-2026-112507 / 112474 / 112514 / 112517 / 112679** | Stripped `com.apple.kernel`; 356+ changed funcs, no clean “add bounds” fingerprint | Syscall / mach trap surface — needs symbolized KC or Apple sample PoC |

### Tier C — advisory-only / delta-mining exhausted for uid 0 **[I + prior triage]**

See `reports/cve_priority_triage_27.0.1.md`: core-kernel CVEs (112576, 112606, 65350, 112679 cluster), **65385** (IOKit OOB write — not localized), **112515** (IOHID read — client inert for uid 501). **27.2 delta reads as validation hardening**, not new app-reachable writes (`STATUS.md` items 100–102).

---

## 3. New IPSW-only leads from this pass

1. **`CG-SEC-187882136`** — present only in 24B119 CoreGraphics extract, absent on 24A446 **[O]**. Same class as the shading fix: log string + gate in userspace DSC. High value for another **out-of-process** renderer crash oracle.
2. **Kernel cstring delta:** +1040 / −837 strings 24A446→24B119; AVE HEVC/VPS bounds messages and **`number of temporal layers (prop) is out of range`** align with closed device dead-ends on the VT property path **[O]**.
3. **Surgical kext patches** (`results/patch_hunt_24A446_vs_24B119.json`, ≤24 changed funcs): mostly drivers (USB, GPIO, camera). None mapped to a 27.2 CVE yet except via advisory name — **IOSurface** byte delta +24 is tiny but lost in rebase noise at whole-kext hash granularity; use `lab/kc/semdiff.py` on IOSurface (9 real semantic changes) for 112477.
4. **Uncredited firmware:** SPTM-820.40.23 legs still absent from advisory — stay on your private track.

---

## 4. iOS 26.2 / 26.3 CVEs (newer than 27.0.1)

Apple’s **26.x** line has separate advisories ([26.2](https://support.apple.com/en-us/125884), [26.3](https://support.apple.com/en-us/126346)) with **kernel root** entries (e.g. CVE-2025-46285, CVE-2026-20615/20617 on 26.3). **Do not assume** those are unfixed on **27.0.1** — many are backported into 27.2 or only affect older branches. Use:

- If a CVE appears **only** on 26.3 advisory and **also** on **27.2** snapshot → likely still relevant on 24A446 until 27.2.
- If it appears on 26.x but **not** on 27.2 page → probably already fixed before 27.0.1 or not in that codebase.

Your phone should prioritize the **27.2 list** (this file + `IOS27.2_advisory_crossref.md`).

---

## 5. Recommended hunt order (app on 24A446, IPSW for patch ID)

1. **112611 follow-ons** — weaponize shading OOB or pivot to **187882136** cmap gate (IPSW-guided fuzz).
2. **113910** — steer leak toward stable bytes / pairing with another bug (already strongest kernel **read**).
3. **112621 / 112610** — LinkPresentation + CoreGraphics PDF (userspace DSC diff, no kernel needed to find crash).
4. **112696 / 84494** — ANE IOKit if JPEG path stays gated.
5. **112459** — DCP race (container-reachable **[O]**).
6. **SPTM V1** — unchanged; not in CVE list; needs DMA fire path + §4E, not advisory 1-day.

---

## 6. Commands (IPSW-only workflow)

```sh
# Rank 27.2 CVEs
python3 lab/ipsw_advisory_rank.py reports/apple_ios_27.2_security_content.snapshot.txt --min-score 50

# CoreGraphics security strings (after ipsw dyld extract — see results/cg_ipsw_reverify_2026-11-04.txt)
strings -a /tmp/cg_ipsw_verify/24A446/CG/CoreGraphics | grep CG-SEC || true
strings -a /tmp/cg_ipsw_verify/24B119/CG/CoreGraphics | grep CG-SEC

# Surgical kernel kext ranking
python3 lab/kc/patch_hunt.py lab/kc/kernel-24A446.decompressed lab/kc/kernel-24B119.decompressed --out results/patch_hunt_24A446_vs_24B119.json

# IOSurface semantic patch (112477)
python3 lab/kc/semdiff.py lab/kc/kernel-24A446.decompressed lab/kc/kernel-24B119.decompressed com.apple.iokit.IOSurface --show 5
```

**Beta caveat:** you also have **24B5099f** beta IPSW; **24B119** is the shipped 27.2 restore used above. Re-diff SPTM hash if beta ≠ release (`reports/ipsw_vuln_audit_27.0.1.md` §1).
