# Defensive audit — what 27.2 did *not* clearly close

**Scope:** Offline review of this repo’s evidence (STATUS, OPERATIONAL_TRUTH,
`results/cve_hypothesis_status_2026-11-11.md`, DT/KC notes, duper-cves
crosswalk). No device run. No exploit procedure.

**Builds:** vulnerable generation **24A446** (iOS 27.0.1) vs fixed comparison
**24B119 / 24B5099f** (iOS 27.2). Public Apple notes credit **163** CVEs in
27.2 (incl. ~14 kernel).

**Rule:** “Unpatched in 27.2” here means either (a) the A/B delta shows **no
security-shaped change** on that surface, or (b) a **sibling/residual** is
claimed still open after the named CVE fix. It does **not** mean a usable
kernel R/W primitive exists. Standing readiness remains:

```text
target proof: CLOSED
kread backend: NONE
kwrite backend: NONE
```

Evidence grades: **[O]** observed in this repo’s binaries/device notes;
**[I]** inferred; **[E]** external (duper-cves / public notes) only.

---

## 1. Confirmed *patched* in 27.2 (do not re-hunt as “open”)

| Surface | Why closed by 27.2 | Grade |
|---------|--------------------|-------|
| SPTM DART retype TOCTOU (unganged GAPF race) | Dekker gate + IOMMU read-refcount + optional TLBI verify; `VIOLATION_T8110_DART_UNGANG_GAPF_RACE` | [O] |
| decmpfs **113910** info leak | Produced-vs-expected under-production check (read-only fix) | [O] |
| IOSurface **112477** sel17 lifecycle | `NotReady` / teardown reorder (`client+0xf1`) | [O] |
| mbuf checksum **112476** | `_m_sum16` / `_m_adj_sum16` endpoint bounds | [O] |
| Type-5 PDF shading **112611** | Userspace `nc <= 4 && R == nc` gate | [O] |
| Workqueue lifetime (**112474** candidate) | `_fill_procworkqueue` / `_workq_exit` lock+retain (macOS+iOS delta) | [O] |
| ipc_port request-table consumers (**112507** shape) | 24B119 adds `b.hi` → `brk #0xbffc` on discarded-bound path | [O] |

These are **fixed classes** on 27.2. Residual risk is incomplete attribution
or unreachable producers on 24A446 — not “27.2 left them open.”

---

## 2. Strongest “still open / not localized in 27.2” candidates

### 2.1 IOHID caps-table **siblings** (CVE-2026-112515 neighbourhood) — [O]+[E]

- **[O]** `IOHIDFamily` 27.2 kext delta: **2559→2559** functions; multiset
  changes are codegen/rename; **no localisable bounds fix** (STATUS §123;
  OPERATIONAL / census notes).
- **[E]** duper-cves credit-engine: **4 of 6** caps-table lookup sites still
  unchecked on **both** 24A435 and **24B115** (i.e. claimed **unfixed in
  27.2**). See `reports/DUPER_CVES_CROSSWALK_20261104.md`.
- **Boundary:** Repo closed the **type-2 fast-path UC** as inert [O]. The
  sibling claim is a **preparsed `"hid "` descriptor** OOB-**read**/disclosure
  class, not a demonstrated kwrite. Reach from uid 501 app **unproven**.

**Defensive takeaway:** Treat HID preparsed-descriptor parsing as a **residual
kernel-read** review surface on 27.2 until each lookup site is pinned with a
bounds check on the *shipping* 27.2 image.

### 2.2 SPTM GMMU-TLBI **verify knob off by default** — [O] (defense-in-depth gap)

- 27.2 **adds** hardware TLBI verification, but it is **DT opt-in**
  (`verify-gmmu-tlbis-at-sync`). On 24B5099f DeviceTree, only `/arm-io/sgx`
  is confirmed enabled in this lab’s DT parse; other DART nodes unverified /
  absent.
- External SPTM writeups note the same: verify can be **inert** when the
  property is absent → the **Dekker + refcnt** legs still close the named
  race, but the **verify** leg is not universally armed.

**Defensive takeaway:** Not a “27.2 failed to patch the TOCTOU,” but a
**incomplete harden** on devices/knobs without the DT property. Prior art;
not a new write primitive by itself.

### 2.3 AppleJPEGDriver — **zero semantic 27.2 delta** — [O] (negative localization)

- LC_FUNCTION_STARTS A/B: **no changed functions**; earlier “148 changed”
  was a `bti c` splitter false positive (STATUS §114).
- **Interpretation:** Whatever write/OOB was hunted in items 111–113 was
  **not fixed inside this driver** in 27.2 — either the bug was never there
  on the VT path, or it lives elsewhere.
- Repo also exhausted the openable JPEG selector surface for OOB stores →
  **closed as a write lead**, not an active vuln claim.

**Defensive takeaway:** Do not expect a JPEGDriver bounds clamp in 27.2; if
reviewing media codecs, look **outside** this kext.

### 2.4 External “credit-engine” siblings claimed unfixed in 27.2 — [E]

From duper-cves crosswalk (not re-proven here):

| Claim | Class | Notes |
|-------|-------|-------|
| libarchive RockRidge infinite loop | Userspace DoS | Upstream fixed; Apple reportedly didn’t take |
| ImageIO `_APPx::writeToStream` siblings | Userspace | Named CVE may be fixed; siblings claimed open |
| IOHID 4/6 lookups | Kernel OOB read | Same as §2.1 |

These need independent 27.2 binary confirmation before elevating beyond **[E]**.

---

## 3. “Structurally identical in 27.2” but **not** open vulns

| Item | Why identical ≠ unpatched vuln |
|------|--------------------------------|
| WS-A `ldrsw [x19+0xb8]`×64 @ `0xa79db24` | 24B119 left shape unchanged; field is a **bounded internal enum**, not OOB index [O] — CLOSED negative |
| IMF/DCP **client** code | Client identical A→B; fix was elsewhere / unreachable on A15 path [O] |
| ANE H11 program path from uid 501 | Not a “missing 27.2 patch” — **sandbox cannot create** required state [O] |

---

## 4. Large unresolved set (cannot call “unpatched vulns”)

From `results/delta_reconciliation_2026-11-11.md` / CVE hypothesis status:

- A446→B119 core delta: **426** rows → final **unresolved=182**,
  escalated=87, deprioritized=124, eliminated=31, plausible=2 (both
  plausible 84495 sites later **excluded** by source compare).
- Stripped `com.apple.kernel` (`nsyms=0`) blocks naming many CVE sites
  (84495 exact UAF, COW cluster **112576**, layout disclosure **112665**,
  etc.).
- AppleAVE2 / private `pInfo` producer: **unresolved** reachability; 27.2
  adds validators, but public property → private field mapping unproven.

**Defensive takeaway:** Unresolved deltas are **review debt**, not a list of
confirmed 27.2 0-days.

---

## 5. What *this* repo has *not* demonstrated on either build

- Stable KASLR leak / aimed kernel pointer
- Attacker-chosen kernel destination + value
- Kernel R/W, ucred patch, uid 0, jailbreak

So even where a class looks “unfixed in the delta,” the lab has **no**
evidence it is an exploitable privilege boundary break on iPhone14,6.

---

## 6. Priority order for a *defensive* 27.2 residual review

1. **Re-pin IOHID caps-table lookups on a 27.2 KC** — confirm or refute the
   4/6 sibling claim with instruction-level bounds checks [O needed].
2. **Inventory DT `verify-gmmu-tlbis-at-sync` across dart nodes** on shipping
   27.2 DeviceTrees (already partially done for 24B5099f).
3. **Spot-check duper-cves ImageIO / libarchive sibling claims** against
   27.2 dyld_shared_cache (userspace only).
4. **Do not** reopen closed write leads (IOSurface 112477, JPEGDriver,
   openable IOKit census, decmpfs-as-write, WS-A) without new evidence.

---

## 7. Sources

- `docs/OPERATIONAL_TRUTH.md`
- `results/cve_hypothesis_status_2026-11-11.md`
- `results/delta_reconciliation_2026-11-11.md`
- `results/surface_hunt_open_leads_2026-11-04.md`
- `reports/DUPER_CVES_CROSSWALK_20261104.md`
- STATUS §98–§124, §114 (JPEGDriver identity), §123 (IOHID)
- Apple: “About the security content of iOS 27.2 and iPadOS 27.2”
