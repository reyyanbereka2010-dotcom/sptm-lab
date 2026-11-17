# G3 — 27.3-beta TLBI-verify DT knobs — graded verdict

**Grey item:** `docs/GREY_AREAS.md` §G3 (H4)  
**Builds:** 27.2 train DT (`lab/dt/27.2/`, 24B5099f parse on disk) vs 27.3 beta 24C5037i (`lab/dt/27.3/knobs.txt` + prior DT report)  
**Host-only.** No device. No IPSW re-diff (27.3 Firmware extract empty under `sptm-27.3b/24C5037i__iPhone14,6/Firmware/`).

---

## Branch picked

**OPEN — knobs genuinely removed from the 27.3-beta boot DeviceTree** (not renamed/relocated under the same property names on any dumped node).

G3's CLOSED arm ("merely renamed/relocated → 27.2-equal verification leg") is rejected on DT evidence: the three 27.2 opt-in names do not appear anywhere in the 27.3 knob dump.

---

## DT evidence [O]

| Knob | 27.2 (`gpu,t8110` / sgx in `lab/dt/27.2/knobs.txt`) | 27.3 beta (`lab/dt/27.3/knobs.txt`) |
|------|------------------------------------------------------|-------------------------------------|
| `verify-gmmu-tlbis-at-sync` | `1` | **absent** (0 hits tree-wide) |
| `gmmu-tlbi-verification-reg` | `0x204017038` | **absent** (0 hits tree-wide) |
| `gmmu-tlbi-verification-bit` | `16` (`0x10`) | **absent** (0 hits tree-wide) |
| `issue-gmmu-tlbis-at-retype` | absent | absent |

Cross-checks [O]:

- `lab/dt/27.2/knobs.txt` lines 232–238: `compatible = gpu,t8110` carries all three verify knobs.
- `lab/dt/27.2/dtree.dtree.json`: same three property keys present (multiple path encodings of the sgx node).
- `lab/dt/27.3/knobs.txt`: ripgrep for `verify-gmmu-tlbis|gmmu-tlbi-verification|issue-gmmu-tlbis|tlbi|sgx|gpu,t8110` → **no matches**. Header records a prior full parse (`blob 243828 B`, 338 nodes → `dtree.dtree.json` at generation time).
- `reports/DT_knob_state_27.2_24B119_vs_27.3_beta_24C5037i.md`: same headline table — knobs **absent** on `/device-tree/arm-io/sgx` in 27.3 beta; 19 `dart-*` nodes both sides; `dart-options` layout unchanged.

**Not a rename under a new string in the knob dump [O]:** no `tlbi` / `verify-gmmu` / `gmmu-tlbi` token appears in 27.3 `knobs.txt` at all.

### Artifact gap (stated, not re-parsed)

| Path | Status 2026-11-15 |
|------|-------------------|
| `lab/dt/27.3/knobs.txt` | present [O] |
| `lab/dt/27.3/dtree.dtree.json` | **missing** [O] |
| `lab/dt/27.3/dtree.raw` / `DeviceTree.d49ap.im4p` | **missing** [O] |
| `lab/dt/27.2/{knobs.txt,dtree.dtree.json,dtree.raw,…}` | present [O] |

No raw 27.3 DT is on disk to re-run `parse_devicetree.py`. Verdict rests on `knobs.txt` + the existing DT report (both [O] from the prior parse). Do not treat this as a live re-parse.

---

## SPTM-side cross-check [O]

`SPTM-820.60.12` (27.3 beta) still embeds the DT property **names and error strings** [O]:

- `reports/SPTM_vuln_hunt_27.0.1_to_27.3_beta_2026-11-04.md` — retained: `verify-gmmu-tlbis-at-sync` / `gmmu-tlbi-verification-*` firmware strings; H4 framed as DT knobs removed vs SPTM code present.
- `reports/SPTM_analyze_27.0.1_vs_27.3_beta.md` / `reports/SPTM_diff_27.0.1_24A446_vs_27.3_beta_24C5037i.md` — string hits include `verify-gmmu-tlbis-at-sync`, `gmmu-tlbi-verification-reg`, `gmmu-tlbi-verification-bit`, and diagnostics (`Failed to verify TLBI`, reg-not-set, bit out of range).
- `reports/SPTM_vuln_hunt_27.3_beta_2026-11-04.md` — 27.2 hardening legs still present in image (`verify-gmmu-tlbis`, `issue-gmmu-tlbis-at-retype`, …).

So: **DT advertisement removed; SPTM still knows the knob vocabulary.** That is exactly G3's OPEN consequence ("drain-verify moved/renamed in firmware → new SPTM lever to hunt"), not CLOSED ("verification leg unchanged / 27.2-equal because knobs only relocated in DT").

---

## Residual fork [I] (does not reopen G3)

With DT knobs gone and SPTM strings still present, runtime behavior forks three ways — all [I], none decided by this host-only pass:

1. **Always-on** — verification enabled without DT opt-in on this train.
2. **Relocated** — enablement moved to a non-DT channel or a property name not in the 27.3 knob dump.
3. **Packaging drift** — beta DT omit; release may restore the 27.2 sgx block.

These are follow-on questions (firmware default-path RE; optional live DT property read on a 27.3 beta device **[D]**). They do **not** restore the CLOSED reading of G3: the grey wording asked whether 27.3 beta removed/relocated the **DT knobs** relative to 27.2, and the DT answer is removal (absent under the known names, tree-wide in the surviving dump).

---

## Grade

| Question | Answer |
|----------|--------|
| Present on 27.2 sgx? | Yes [O] |
| Present on 27.3 beta DT (same names, any node in `knobs.txt`)? | No [O] |
| SPTM still carries strings? | Yes [O] |
| G3 branch | **OPEN (DT knobs gone)** |
| CLOSED (renamed/relocated → 27.2-equal)? | Rejected |

VERDICT: OPEN (DT knobs gone; SPTM strings remain — always-on/relocated/packaging-drift [I])
