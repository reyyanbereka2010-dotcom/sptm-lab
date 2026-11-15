# Apple security advisory cross-reference — iOS 27.2 (published 2026-10-26)

**Status:** advisory cross-reference against the lab's reverse-engineering
findings. It establishes **[O]**-vs-**[I]** claims only; it does not
establish that any CVE listed below *is* the SPTM DART retype defect, and
no CVE is claimed to correspond to it. All CVE facts below are transcribed
from Apple's "About the security content of iOS 27.2 and iPadOS 27.2"
page (published 2026-10-26); component names, impacts, and descriptions
are Apple's.

## 1. Is the SPTM DART/GMMU retype hardening credited in 27.2?

**Result: no advisory entry names SPTM, DART, GMMU, IODARTFamily, or any
DMA/IOMMU mechanism.** The closest component is the generic "Kernel"
bucket. Finding: the 27.0.1→27.2 hardening this lab reverse-engineered
(`iommu_read_refcnt` gate, `verify-gmmu-tlbis-at-sync` TLBI verification,
`uat_dekker_gate_lock`, `VIOLATION_T8110_DART_UNGANG_GAPF_RACE` — see
`docs/analysis/FINDINGS_27.0.1_to_27.2.md`) is **most plausibly uncredited** in the
advisory.

Generic "Kernel" CVEs were screened for a plausible match; none is a
confident correspondence:

| CVE | Why not a match |
|---|---|
| CVE-2026-112501 (race condition, "improved state handling", impact: unexpected system termination only) | Closest in *mechanism* (race + state handling, cf. the Dekker gate), but Apple's stated impact is termination-only — it does not match a stale-DMA-translation window whose expected payoff is kernel memory read/write. [I] |
| CVE-2026-112576 (memory integrity, copy-on-write pages) | Closest in *theme* (page-integrity state change), but is explicitly about copy-on-write pages; our defect is a DART/GMMU retype-vs-DMA race. Different mechanism. [I] |
| All other Kernel CVEs (112517, 112516, 112514, 65350/112679, 84495/112474, 112698, 112476, 112606, 112665, 112624) | UAF/OOB-read/OOB-write/type-confusion/info-disclosure entries with no retype, DMA, IOMMU, or TLB connection in impact or description. [I] |

**Consequence [I]:** if the 27.0.1 behavior this lab documented is a real
vulnerability, Apple's 27.2 fix for it carries no CVE and no credit —
which strengthens the case (per METHODOLOGY §8) for reporting our 27.0.1
findings to Apple through a separate channel, and means our report need
not cite an existing CVE. It also means **we cannot claim to have "found"
any CVE**; the 27.2 binary diff remains our only evidence of what was
fixed.

## 2. 27.2 CVEs intersecting the BYPASS_DESIGN §3.1 client stacks

Every CVE fixed in 27.2 is by definition present (unfixed) in our target
build **24A446 (27.0.1)** on iPhone14,6. Relevant to the §3.1 DART/client
table:

| §3.1 stack (DART) | 27.2 CVE(s) on that stack | Apple impact wording | Relevance to campaign |
|---|---|---|---|
| `dart-usb` (0x04) — IOUSBHostFamily (**primary**) | CVE-2026-112479 (USB, OOB read) | "A malicious USB device may be able to cause unexpected system termination or read kernel memory" | Confirms the primary stack is a kernel-memory-reachability surface — but via a *malicious USB device*, a different (physical, read-only) principal than our userspace threat model. Do not conflate. |
| `dart-ane` (0x0f) — ANE user client (**secondary**) | CVE-2026-112696, CVE-2026-84494 (Apple Neural Engine, OOB writes) | "An app may be able to cause unexpected system termination or corrupt kernel memory" / "…write kernel memory" | App-driven kernel corruption/write via the ANE client — corroborates that the ANE client stack is app-reachable with kernel-RW-grade impact on 24A446. [I] Raises ANE's value as the §3.1 DMA client (and possibly as a fallback disclosure side-primitive), while remaining a separate defect. |
| IOSurface-backed stacks: `dart-avd`, `dart-jpeg0/1`, `dart-ave` (**secondary**) | CVE-2026-112477 (IOSurface, race condition) | "An app may be able to cause unexpected system termination or corrupt kernel memory" | Directly on the backing store of the secondary stacks' mappings (IOSurface-backed buffers, §3.1). |
| `dart-avd` / `dart-ave` adjacent (VideoToolbox/AVE) | CVE-2026-112689, CVE-2026-112470, (CVE-2026-112469, -468 termination-only, CVE-2026-112466 kernel read) (AVEVideoEncoder); CVE-2026-86969, CVE-2026-112688 (CoreMedia) | "…corrupt kernel memory" / "…read kernel memory" | Same client families as the §3.1 `dart-avd`/`dart-ave` rows. |
| `dart-dcp` (0x05) — IOMobileFramebuffer (**tertiary**) | CVE-2026-112459 (IOMobileFrameBuffer, race condition) | "An app may be able to cause unexpected system termination or corrupt kernel memory" | Directly on the tertiary stack; app-driven race on 24A446. |
| Substrate of all IOKit clients (incl. `IODARTMapperClient`, step 4) | CVE-2026-65385 (IOKit, OOB write) | "A buffer overflow may result in memory corruption and unexpected app termination" | Generic; no DART association claimed. |
| `dart-sio` adjacent (weak) | CVE-2026-112515 (IOHIDFamily, OOB read) | "…read kernel memory" | Weak stack; noted for completeness. |
| — (not in §3.1) | CVE-2026-112554 (IOStorageFamily, OOB read) | "…read kernel memory" | No §3.1 stack; recorded only for the CVE inventory. |

**Reading [I]:** the 27.2 advisory independently confirms that our chosen
§3.1 client stacks (USB, ANE, IOSurface/AVD, DCP) are all *app-reachable,
kernel-memory-relevant surfaces on 24A446* — useful corroborating context
for the threat-model assumption "(a) drives a DMA-capable device through a
documented client stack." None of these CVEs is our defect (none involves
page retype, DMA-after-retype, or IOMMU translation lifetime), and none
obsoletes the campaign: on 24A446 they are simply additional, independent
bugs.

## 3. Campaign and disclosure implications

1. **Build pinning (action item).** All "fixed-side" artifacts in this lab
   (SPTM-820.40.23 `sptm_27.2.bin`, the 24B5099f DeviceTree, the FINDINGS
   diff) come from the **24B5099f beta restore IPSW**. The advisory
   announces the **final** 27.2 release (2026-10-26). Before the §7
   negative control is run, fetch the final 27.2 IPSW for iPhone14,6 and
   re-verify: (a) the SPTM image hash against `sptm_27.2.bin`; (b) that
   `verify-gmmu-tlbis-at-sync` still exists only on `/arm-io/sgx`
   (reports/DT_knob_state_24A446_vs_24B5099f.md). If the final SPTM differs
   from 24B5099f, re-run the FINDINGS diff against the final image.
2. **Target pinning.** The hardware campaign stays pinned to 24A446
   (27.0.1); 27.2 devices will now be prompted to update. Record the exact
   build of every device used per METHODOLOGY §5/§8.
3. **Disclosure timing.** With no CVE corresponding to the retype hardening
   (§1 above), a report to Apple would document the 27.0.1 behavior as an
   independently-found issue that 27.2 appears to have silently fixed. The
   lab's claim boundary stands: our evidence is binary-diff evidence, and
   we do not assert why Apple made the change or whether it credits anyone.
