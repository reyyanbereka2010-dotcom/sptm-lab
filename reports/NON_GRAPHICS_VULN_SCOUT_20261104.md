# Non-graphics vulnerability scout — 24A446 [O/I]

Scope: **no Metal / AGX / IOSurface / IMF display / VT in-app campaigns** as primary leads. Sources: repo diff (`diff-out/`), `exploit_core.py`, device hunts, `reports/cve_priority_triage_27.0.1.md`.

---

## Tier 1 — **Confirmed on MiPhone today** (exploit something real)

| ID | Class | Primitive | Root? |
|----|-------|-----------|-------|
| **CVE-2026-112706** | CoreMedia **bytestream XPC** | Cross-sandbox **read**, dir enum, path oracle (`fdleak`, `cmsweep`) | No — userspace only |
| **CVE-2026-113910** | **decmpfs** / AppleFSCompressionTypeZlib | **Kernel heap bytes** in app `read()` after under-produced chunk | No — **read-only**; 27.2 adds `chunk %u produced %lld of %lld expected` check [O] |
| **CVE-2026-112611** | QuickLook **Type-5 shading** PDF | **OOB write** of doubles in **QuickLookUIExtension** (`qltest`) | No — crash/oracle, not kwrite |
| **CVE-2026-112621** | LinkPresentation **HEIC** | Linear heap OOB in transcode (`lpheic`) | No — mostly in-process DoS |

**Composition:** `chain quick-noheic` runs S2/S2b/S3 without graphics. **Still no S5** (kernel write / uid 0).

---

## Tier 2 — **Best kernel-write-shaped leads** (not proven)

### CVE-2026-112507 — NECP resolver TLV parser [I]

- **27.2 delta [O]:** `necp_set_socket_resolver_signature_from_parameters` grows 248→448 ins; more TLV length checks; path from **`mptcp_subflow_sosetopt` ← setsockopt** (`reports/cve_priority_triage_27.0.1.md` §8).
- **24A446 kernel [O]:** strings include `%s: Invalid TLV length (%u)` — fix is **stricter parsing**, not absence of parser.
- **App tool:** `necpfuzz` (bounded TLV blobs + `PF_SYSTEM` socket). **Reach of vulnerable store [I]** — needs MPTCP subflow + platform NECP session (entitlement wall for full session).
- **Not graphics.**

### AppleJPEGDriver — IOKit DMA (dart-jpeg) [O blocked]

- Container **opens** types 0–7; **10-selector** 2022 table decoded [O].
- **Blocked:** `s8=0xe00002bc` without kernel patch of `[uc+0x108]` ent bool — **needs kern rw first** (circular with SPTM §4E).
- **Not graphics** (still imaging silicon, not AGX/IOSurface).

### dart-usb / IOUSBHost [D]

- BYPASS_DESIGN primary DMA client historically; **AppleUSBHostController** rejects types 0–7 from app [O]. Real client type **unnamed** — no harness in JBApp yet.

### SPTM §4E TOCTOU [design]

- Only in-repo path whose end state is **kernel PTE write → cred patch**. **Device campaigns 2026-11-04:** all non-graphic §4B formations still **canary-only** (`results/CAMPAIGN_20261104.md`).

---

## Tier 3 — **27.2 diff scout** (non-graphics kext size churn)

Tool: `lab/scour_diff_security.py` (skips IOSurface/GPU/AV/display kext names).

Notable **text size** changes (needs semdiff follow-up, not auto-vuln):

| Kext | Δ `__TEXT_EXEC` | Notes |
|------|-----------------|--------|
| `com.apple.kernel` | **+97 KB** | NECP/BSD/net validation cluster [I] — see §8.3 triage |
| `com.apple.filesystems.apfs` | large shrink | filesystem churn — no app trigger pinned |
| `com.apple.security.sandbox` | +520 B | tiny — profile logic |
| `com.apple.iokit.IOBiometricFamily` | −600 B | auth stack |
| `com.apple.iokit.IONVMeFamily` | −4.5 KB | storage |
| `com.apple.kec.corecrypto` | +1.3 KB | crypto |

**AppleFSCompressionTypeZlib** (decmpfs): **15 changed funcs**, under-production log string in 27.2 [O] — directly tied to **113910**.

---

## Tier 4 — **Closed after audit** (do not re-fuzz blindly)

| Surface | Why closed [O] |
|---------|----------------|
| **ANE 112696/84494** | 11 selectors; `uc_flow_audit` **0** bad stores |
| **IOKit “callable” methods** | Input-ignoring NOP/query stubs |
| **Metal 1 GB blit** | Stall only, canary intact |
| **AVE NTL from app** | Property never sticks — N=1 always |
| **8/36 Mach services** | No input path (fontservicesd gated) |

---

## Tier 5 — **Explicitly out of scope** (graphics / display)

IOSurface 112477, IMF 112459, AGX, VT/IOSurface campaigns, Metal, scaler **pte-named false positives**, DCP/imfrace — documented elsewhere; **not counted** as new leads here.

---

## Device pass [O] — `results/non_graphics_hunt_20261104_213215.log`

| Probe | Result |
|-------|--------|
| **necpfuzz** | 5/5 bounded `setsockopt` **OK** on TCP fd; `PF_SYSTEM` opens — **does not prove** resolver TLV parser hit [I] |
| **decmpfs** | 128 KiB leak repeat OK; occasional `0xfffffff…` qwords in classify (read-only) |
| **fdleak** | Full **839680 B** MediaLibrary.sqlitedb vend; TCC paths denied |
| **ioscall 17** | **Success** (included for 112477 completeness — graphics-adjacent surface) |
| **chain quick-noheic** | **4/4** QuickLook shading crashes; still **uid=501** |

---

## Recommended next work (non-graphics)

1. **Device:** `lab/run_non_graphics_hunt.sh` → log under `results/non_graphics_hunt_*.log`.
2. **Host:** capstone diff **NECP** `0xa51f4f4` (24A446) vs 27.2 `0xa5608e0` — map TLV length branches [D].
3. **Host:** `python3 sptm_jb.py --mock-host --stage B` with `lab/staging_mock_server.py` (wire only).
4. **Pairing:** use **113910 groom** only to classify leak bytes when a **separate write bug** appears — not as kwrite.
5. **USB/JPEG:** only after **kern rw** or new reachability proof for dart-usb client type.

**Honest bottom line:** The repo already contains **working non-graphic bugs** (112706, 113910, 112611). **None compose to uid 0.** The highest-value **unproven kernel write** candidates are **112507 (NECP)** and **SPTM §4E**; everything else is read, userspace corrupt, or blocked on entitlements.
