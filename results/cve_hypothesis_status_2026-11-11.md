# Consolidated CVE-hypothesis status — iOS 27.0.1 → 27.2

Target: iPhone14,6 / A15 / iOS 27.0.1 build 24A446, sandboxed helper uid 501.
Fixed comparison: iOS 27.2 build 24B119. This report consolidates the device
receipts, source/binary audits, crash correlation, and the 426-row delta
reconciliation; it does not treat a patch, crash, successful API call, or
pointer-shaped qword as proof of kernel R/W.

## Status rule

- **Supported** means the stated bug class or patch attribution is supported by
  the available evidence. It does not mean a usable exploit primitive exists.
- **Contradicted** means the tested device/path or proposed attribution is
  contradicted. It does not dispute that Apple may have fixed a related bug on
  another configuration.
- **Unresolved** means the artifacts do not establish the exact site, producer,
  attribution, or app reachability needed to decide the hypothesis.

## Supported

| CVE / hypothesis | Supported finding | Boundary | Evidence |
|---|---|---|---|
| **CVE-2026-113910** — decmpfs | Reproducible kernel-side uninitialized/residual-byte disclosure through a normal file read; 24B119 adds the produced-versus-expected check. | Read-only. The exact-image replay found 0 A446 image pointers, 15 one-off high-half-unverified values, and 0 stable nonzero offsets; no KASLR oracle or write sink. | [`kernel_candidate_ranked_review_2026-11-09.md`](kernel_candidate_ranked_review_2026-11-09.md), [`decmpfs_exact_classifier_recheck_2026-11-10.md`](decmpfs_exact_classifier_recheck_2026-11-10.md) |
| **CVE-2026-112477** — IOSurface selector 17 | Reachable pre-fix stale-client notification-node lifecycle/UAF condition; the 24B119 client-state gate and teardown ordering are a concrete hardening delta. Existing panic evidence is consistent with a null-lock/DoS outcome. | Client and node are distinct `kalloc_type` objects; no controlled replacement, attacker-selected pointer/value, arbitrary write, or kread/kwrite was obtained. | [`iosurface_sel17_uaf_closure_2026-11-09.md`](iosurface_sel17_uaf_closure_2026-11-09.md), [`iosurface_112477_allocator_resolution_2026-11-10.md`](iosurface_112477_allocator_resolution_2026-11-10.md), [`crash_delta_correlation_2026-11-11.md`](crash_delta_correlation_2026-11-11.md) |
| **CVE-2026-112476** — mbuf checksum bounds | `_m_sum16` and `_m_adj_sum16` gain endpoint/chain bounds checks consistent with the advisory's kernel OOB-read class. | This is read-bounds hardening, not evidence of a general kernel read or write primitive. | [`cve_2026_84495_candidate_matrix_2026-11-10.md`](cve_2026_84495_candidate_matrix_2026-11-10.md), [`m_adj_sum16_offset_bounds_recheck_2026-11-10.md`](m_adj_sum16_offset_bounds_recheck_2026-11-10.md) |
| **CVE-2026-112611** — Type-5 PDF shading | Attacker-controlled userspace OOB write/crash is reproduced in the CoreGraphics/QuickLook path, and the fixed build adds the `nc <= 4 && R == nc` gate. | The corruption is in a renderer process, not the kernel; no privilege crossing or kernel R/W follows from this result. | [`coregraphics_recheck_2026-11-09.md`](coregraphics_recheck_2026-11-09.md), [`cve_2026_112611_adapter_replay_2026-11-08.md`](cve_2026_112611_adapter_replay_2026-11-08.md) |

## Contradicted for the measured A15/sandbox path

| CVE / hypothesis | Contradicted proposition | What remains true | Evidence |
|---|---|---|---|
| **CVE-2026-112459** — IMF/DCP race/guard | The instantiated A15 selector path does not provide the proposed kernel R/W sink: resolved implementations are unsupported or ignore the tested index; selector-94 calls returned `kIOReturnUnsupported`. | Other DCP/IMF implementation or provider-side lifecycle questions are not a universal proof of nonexistence. | [`dcp_guard_uaf_exploitability_recheck_2026-11-09.md`](dcp_guard_uaf_exploitability_recheck_2026-11-09.md) |
| **CVE-2026-112696 / 84494** — ANE program/PIBMI write route | The uid-501 H1x path cannot create the required program/descriptor state: selector 2 remains `0xe00002c2`, and mapped-memory probes return `kIOReturnBadArgument`. | A privileged/internal producer could be a separate configuration; it was not reached on this device. | [`ane_reference_zero_static_close_2026-11-08.md`](ane_reference_zero_static_close_2026-11-08.md), [`ane_program_create_map_gate_2026-11-08.md`](ane_program_create_map_gate_2026-11-08.md) |
| **CVE-2026-112507 / 112474** — Mach-port request-table attribution | The request-table change is not supportable as the iOS-only 112507/112474 fix: the same wave changed on macOS where those CVEs are not credited, and no reachable producer supplied an attacker-controlled invalid `ie_request`. | The A446 code remains a static write-shaped consumer; the producer invariant and exact CVE attribution are separate unresolved questions. | [`cve_2026_84495_candidate_matrix_2026-11-10.md`](cve_2026_84495_candidate_matrix_2026-11-10.md), [`krw_probe_2026-11-10d/REPORT.md`](krw_probe_2026-11-10d/REPORT.md) |
| **CVE-2026-112474** — IGMP/MLD join/leave arm | App membership churn does not reach the changed zero-transition: last-leave functions are unchanged, while the changed relq drain is interface detach, which is privileged/system-controlled. 4.7M+ bounded operations produced no fault. | A separate workqueue lifetime change is still under attribution review; this multicast vehicle is closed. | [`cve_2026_112474_multicast_2026-11-11.md`](cve_2026_112474_multicast_2026-11-11.md) |
| **CVE-2026-112515** — IOHID as a general kread/kwrite route | The localized family is an unchecked secondary-table OOB **read** into an internal HID record, not an arbitrary destination/value write; the sandbox did not deliver a caller-controlled `"hid "` descriptor. | A user-visible disclosure through a separate HID-report path remains untested; no kernel pointer leak was shown. | [`iohid_caps_oob_exact_pair_2026-11-10.md`](iohid_caps_oob_exact_pair_2026-11-10.md) |
| **CVE-2025-24257** — IOGPU bitmap regression | The historical small-capacity trigger is rejected before bitmap initialization; the minimum-capacity guard is present in 24A446, 24B119, and 24B156. | Adjacent VM counter hardening is a separate static issue, not this bitmap primitive. | [`iogpu_bitmap_vm_lock_recheck_2026-11-09.md`](iogpu_bitmap_vm_lock_recheck_2026-11-09.md) |
| **AppleFirmwareKit selector 1** — counted overwrite candidate | The static `client+0x108+i*8` shape cannot be exercised on this SE 3: no AFK shared-memory service/user client appeared in the registry, so zero calls were made. | It remains a hardware/configuration-dependent static candidate, not an A15 reachable primitive. | [`ghidra_delta_write_recheck_2026-11-08.md`](ghidra_delta_write_recheck_2026-11-08.md) |

## Unresolved

| CVE / hypothesis | Why unresolved | Current evidence boundary |
|---|---|---|
| **CVE-2026-84495** — exact core-kernel UAF site | Apple advisory/fixed-build evidence supports the existence of the UAF class and fix, but source comparison excluded the two earlier shared candidates (`_ipc_port_dnnotify` and `IOSKMapper::free`). The stripped iOS residual has no exact function/trigger attribution. | No 84495-attributable crash, corruption, controlled kernel write, kread, uid 0, or jailbreak. [`cve_2026_84495_attribution_audit_2026-11-11.md`](cve_2026_84495_attribution_audit_2026-11-11.md) |
| **CVE-2026-112474** — core-kernel workqueue candidate | `_fill_procworkqueue`/`_workq_exit` show a real lock+retain lifetime fix in the pure macOS 27.0.1→27.2 delta, but the exact advisory attribution is not provable from binaries and the sandbox cannot reach the required workqueue/process operations (`posix_spawn` and enumeration are denied). | Static lifetime fix supported; CVE identity and app reachability unresolved. [`cve_2026_112474_2026-11-11.md`](cve_2026_112474_2026-11-11.md) |
| **CVE-2026-112507** — NECP resolver TLV | Public socket-option machinery is reachable, but bounded probes returned ordinary validation errors and did not demonstrate that a resolver-session TLV reaches the rewritten parser. | Static candidate only; no crash, disclosure, controlled state change, or kernel write. [`necp_112507_miphone_recheck_2026-11-09.md`](necp_112507_miphone_recheck_2026-11-09.md) |
| **CVE-2026-112576** — COW memory-integrity cluster | The macOS control names a COW/copy-on-read cluster, but ten stripped iOS VM rows cannot be separated per function from other VM CVEs. | The rows remain unresolved, not assigned to 84495 and not treated as an app-controlled primitive. [`cve_2026_84495_candidate_matrix_2026-11-10.md`](cve_2026_84495_candidate_matrix_2026-11-10.md) |
| **CVE-2026-112610** — CoreGraphics used-CMap | The patched dimension/clamp path is plausible, but the embedded-CMap vehicle did not reach the residual `_csr_create` loops. | Static userspace lead; no device crash or kernel boundary crossing established. [`coregraphics_recheck_2026-11-09.md`](coregraphics_recheck_2026-11-09.md) |
| **CVE-2026-113950** — font parser | The A15 parser library has a strong new `Push`/`Pop` bounds-check cluster, but the exact pre-fix condition and CVE-to-function mapping are not proven from stripped binaries. | Userspace parser hypothesis only; no kernel primitive. [`coregraphics_recheck_2026-11-09.md`](coregraphics_recheck_2026-11-09.md) |
| **CVE-2026-112468/112469/112470/112689/112705** — AppleAVE2 private producer | The kext-side validation changes and an unrelated fixed-address AVE panic are real, but the private `pInfo`/`psPSContext` producer from a sandboxed VideoToolbox request is not decoded or shown to carry the dangerous values. | Ordinary public properties rejected or normalized the tested values; private reachability remains open. [`kernel_candidate_ranked_review_2026-11-09.md`](kernel_candidate_ranked_review_2026-11-09.md), [`ave_producer_artifact_audit_2026-11-10.md`](ave_producer_artifact_audit_2026-11-10.md) |
| **CVE-2026-112665** — kernel-layout disclosure | No localized function, caller, or user-visible disclosure was established; the IOHID caps pair must not be relabeled as 112665. | Unresolved advisory mapping, not evidence of kread. [`iohid_caps_oob_exact_pair_2026-11-10.md`](iohid_caps_oob_exact_pair_2026-11-10.md) |
| **Remaining core-kernel CVE rows** — 112606, 65350, 112679, 112517, 112516, 112514, 112698, 112501, 112624, and residual 426-row matches | The 24A446 kernel is stripped; the final reconciliation retains 182 unresolved rows, and 196 rows lack both verified symbols and source-file evidence. | These are review candidates, not exploit claims. [`delta_reconciliation_2026-11-11.md`](delta_reconciliation_2026-11-11.md) |

## Consolidated conclusion

The evidence supports two material app-reachable kernel-side findings on this
exact device: a read-only decmpfs disclosure (113910) and a reachable IOSurface
lifecycle/UAF condition whose demonstrated consequence is DoS (112477). It also
supports several static read-bounds, userspace, and patch-attribution findings.
It does **not** support a stable kernel
pointer leak, attacker-controlled kernel destination/value pair, arbitrary
kernel read/write, credential mutation, uid 0, or jailbreak.

Authoritative readiness remains:

```text
target proof: CLOSED
kread backend: NONE
kwrite backend: NONE
```
