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
| **CVE-2026-112468/112469/112470/112689/112705** — AppleAVE2 private producer | Exact A/B `CheckInfo` and downstream-validator disassembly corrects one stale inventory item: 24A446 already reads and rejects `pInfo+0x420 >= 0x15` at `0x842bd2c`. The reviewed candidate offsets are validation/logging/rejection reads; no candidate-field store was identified. The private producer is still not shown to carry the dangerous values. | `AVE_PSInfo_Make` remains an intra-object overwrite candidate, not controlled kernel corruption. The producer's `x19+0x318` has not been proven to be kext `pInfo`, public HEVC properties have not been mapped to the dangerous private fields, and no independently validated sentinel readback, controlled kernel destination/value, disclosure, or KRW was obtained. | [`../STATUS.md`](../STATUS.md), [`kernel_candidate_ranked_review_2026-11-09.md`](kernel_candidate_ranked_review_2026-11-09.md), [`ave_producer_artifact_audit_2026-11-10.md`](ave_producer_artifact_audit_2026-11-10.md), [`ave_hevc_props_device_recheck_2026-11-10.md`](ave_hevc_props_device_recheck_2026-11-10.md) |
| **CVE-2026-112665** — kernel-layout disclosure | No localized function, caller, or user-visible disclosure was established; the IOHID caps pair must not be relabeled as 112665. | Unresolved advisory mapping, not evidence of kread. [`iohid_caps_oob_exact_pair_2026-11-10.md`](iohid_caps_oob_exact_pair_2026-11-10.md) |
| **Remaining core-kernel CVE rows** — 112606, 65350, 112679, 112517, 112516, 112514, 112698, 112501, 112624, and residual 426-row matches | The 24A446 kernel is stripped; the final reconciliation retains 182 unresolved rows, and 196 rows lack both verified symbols and source-file evidence. | These are review candidates, not exploit claims. [`delta_reconciliation_2026-11-11.md`](delta_reconciliation_2026-11-11.md) |

## Consolidated conclusion

The evidence supports two material app-reachable kernel-side findings on this
exact device: a read-only decmpfs disclosure (113910) and a reachable IOSurface
lifecycle/UAF condition whose demonstrated consequence is DoS (112477). It also
supports several static read-bounds, userspace, and patch-attribution findings.
The AppleAVE2 lead remains an unresolved producer/reachability hypothesis, not
a validated kernel R/W path: A446's existing `pInfo+0x420 < 21` check corrects
the stale “absent” inventory item but does not establish attacker control; the
reviewed candidate accesses contain no identified candidate-field store,
`AVE_PSInfo_Make` remains intra-object, and neither producer-object identity
nor public-property-to-`pInfo` mapping is proven.
It does **not** support a stable kernel
pointer leak, attacker-controlled kernel destination/value pair, arbitrary
kernel read/write, credential mutation, uid 0, or jailbreak.

Authoritative readiness remains:

```text
target proof: CLOSED
kread backend: NONE
kwrite backend: NONE
```

## Final reconciliation and device frontier — 2026-11-11

The complete A446→B119 delta set contains **426** rows. Final dispositions are
**unresolved=182, escalated=87, deprioritized=124, eliminated=31, plausible=2**.
Baseline-to-final movements are `unresolved->eliminated=2`,
`eliminated->escalated=87`, and `eliminated->unresolved=32`. Independent
verification of the original 148 eliminations confirmed 29, revoked 87, and
left 32 unresolved. The subsequent `fp`/`x29` alias correction changed labels,
not verdicts. Rows without verified symbol or exact source mapping remain
uncertain; an escalated row is not an exploit primitive.

The two plausible rows are `_ipc_port_dnnotify` and `IOSKMapper::free`. Source
comparison excludes both as the exact CVE-2026-84495 site. The vendor-described
core-kernel UAF remains supported as a bug class, but its exact function/site and
trigger remain unresolved. No remaining row establishes an attacker-controlled
kernel destination plus value/disclosure length.

### Corrected IPC producer test

The first long IPC result had a tooling false negative: `IpcRace1` capped each
grow burst at 65,536 ports. With a previously grown 68,266-entry table, that
cap was below the measured headroom and produced zero grow windows. That result
is excluded as producer evidence. After restarting the helper, the corrected
targeted campaign crossed actual growth windows:

| Run | Fresh receipt | Result |
|---|---|---|
| `ipc1race 60 8` | 59 growth windows; final table 68,266; 11,473,392 allocations; 4,388,634 registrations; 4,370,921 cancellations | Survived; no target-band panic/brk |
| `ipc1race 60 8 site2` | 60 growth windows; final table 68,266; 1,006,752 carrier arms; 4,672,483 slot arms; 4,714,010 slot cancellations; 29,064 stale names | Survived; no target-band panic/brk |

The site-2 run kept request-bearing send-right carriers alive during the grow
rescan and slot churn. Both are valid negative producer stress results, not
proof of universal safety and not proof of kernel R/W.

### Latest controlled-evidence boundary

- H1 send-right stress survived with 313,715 owner loops/extractions, 941,145
  registrations, 1,817,814 successful cancels, and 565,854 invalid-name
  results across 2,383,668 accounted calls.
- H2 remains unreachable from the sandbox: all mapping attempts returned
  `0xe00002c2`, with `map ok=0` and `head_reachable=0`.
- Eight decmpfs repetitions yielded only 2 kernel-shaped qwords and
  `stable-same-offset=0`; groom samples contained no exact stable kernel-form
  qword. This is not kread.
- The helper remained `uid=501(mobile)`; no candidate-band panic or controlled
  sentinel change was observed.

Therefore the required exploit proof is still absent: no independent sentinel
readback, no attacker-controlled destination/value pair, no arbitrary kernel
read/write, no credential mutation, uid 0, or jailbreak. The authoritative
readiness state remains:

```text
target proof: CLOSED
kread backend: NONE
kwrite backend: NONE
```

## Post-AVE panic recovered and fuzzsvc open-type false negative — 2026-11-12

### The `ave blind 16464 encode` drop was an AppleAVE2 kernel panic

A fresh crash pull on the reconnected phone returned the artifact missing from
the earlier pass. `panic-full-2026-11-11-230525.0002.ips` (`bug_type 210`)
records, on 24A446 / iPhone14,6 at `2026-11-11 23:05:25 -0600`:

```text
panic(cpu 5 caller 0xfffffff040623358): Kernel data abort.
  pc 0xfffffff03df6fd48  lr 0xfffffff03e085c84
  esr 0x0000000096000047  far 0x0000000100000059
KernelCache slide 0x35ba8000
Panicked task: pid 252: videocodecd, 8 threads
backtrace kext: com.apple.driver.AppleAVE2(913.43.1)@0xfffffff03df622d0->0xfffffff03e132aa7
```

Unsliding by the panic's own slide gives static PC **`0xfffffff0083c7d48`**,
identical to the AppleAVE2 signature already recorded in
`crash_delta_correlation_2026-11-11.md`; the runtime PC also lies inside the AVE
kext load range. `ResetCounter-2026-11-11-230546.ips` confirms `Reset count: 1`
with `rst wdog` boot faults.

This accounts for the drop: the guard-less `fireSetterOnly` arm (`ExploitCore`)
was run with panic-band `N=16464` (`kAVEPartial`) and `encode=true`, and it
produced a real kernel panic in the AVE codec path rather than a silent
userspace exit. The faulting address is a low, non-canonical value (`far
0x0000000100000059`) and the store is kext-local, i.e. the same codec/DoS class,
not an arbitrary-destination/value primitive. No kernel read/write, credential
mutation, or uid transition resulted. The blind panic-band arm is not to be
re-run.

### `fuzzsvc`/`fuzzscan` open-type false negative bounds §301

`cmdFuzzSvc` opens clients with `for t: UInt32 in 0...3` and breaks on first
success, so the §301 `output-pointer candidates=0` grid only exercised:
IOSurfaceRoot t0, IOMobileFramebuffer t0, AppleJPEGDriver t0, H1xANELoadBalancer
t1, AGXAccelerator t1, and AppleCLCD2 t0. This is the same defect fixed in
`ioscensus`/`selsweep` (tooling doc §1.5) but never applied to `fuzzsvc`.

A fresh read-only `probe -types` (uid=501) shows the untested clients are real:
`AppleCLCD2` and `IOMobileFramebuffer` open at types 0..7, and
`H1xANELoadBalancer` opens at type 1 and type 4 only. Thus the reachable type
1..7 clients of AppleCLCD2/IOMobileFramebuffer and the type-4 client of
H1xANELoadBalancer were never opened by §301, and the zero-KPTR result is a
bounded negative over six type-0/1 clients rather than a census of the output
surface. Widening `fuzzsvc`'s loop to `0...7` requires a helper rebuild that was
not performed here. Standing verdict unchanged: `target proof: CLOSED`,
`kread backend: NONE`, `kwrite backend: NONE`, no kernel read/write, no uid 0.

Artifacts: `results/crash_pulls_2026-11-12/panic-full-2026-11-11-230525.0002.ips`,
`results/crash_pulls_2026-11-12/ResetCounter-2026-11-11-230546.ips`,
`results/krw_probe_2026-11-11h/fuzzscan.log`.

## Kernel-lifetime isolation and advisory re-homing — 2026-11-12

This section supersedes the *ranking* (not the reachability negative) of the
`CVE-2026-112474` IGMP/MLD row in **Unresolved/Contradicted** above, and narrows
the `CVE-2026-84495` row. Static A446→B119 comparison only; no new device work.
Cross-build addresses are not comparable, so no global is named from address
equality.

Two restructured kernel lifetimes were isolated in the 24A446→24B119 delta:

| lifetime | [O] change | reachability |
|---|---|---|
| **IGMP/MLD deferred release** | `struct in_multi` gains `+0x51` (bool) and `+0x74` (u32); `struct in6_multi` gains `+0x61`/`+0x84`. Referenced only in B's `_igi_remref` (`0xa5f4dbc`), `igmp_flush_relq` (`0xa5f4a4c`), `0xa5f468c`, `_mli_remref` (`0xa6ee1d0`), `0xa6eff74`; `igmp_flush_relq` adds an overflow-checked `[inm+0x74]` increment + `[inm+0x51]` set before the release, and `igmp.c` assertion lines shift ≈2204→2216 with one new assert. The release callee `inm_remref` is unchanged (A `0xa5c3a44` ≡ B `0xa60663c`, same offset set, no `+0x51/+0x74`). | Network/membership-driven; drain is interface-detach (privileged). Prior 4.7M-op negative stands. |
| **tty_ptmx kqops** | `_ptmx_kqops_process/touch/event` (A `0xa7a38a0/0xa7a3ac8/0xa7a3b98` → B `0xa7e6f9c/0xa7e7278/0xa7e73f8`) plus 5 sibling sites gain a global id→object lookup: `id = [kn_ptr+0xbc] & 0xffffff`, global `lck_mtx` at `0xfffffff00ae00178`, count at `0xfffffff00ae40930`, pointer table at `0xfffffff00ae40928`, bounds-checked, returns checked object or NULL. | Locally app-triggerable (`open("/dev/ptmx")` + kqueue on the master fd). |

### Re-homing by advisory wording [I]

The 27.2 advisory holds **two** core-kernel UAF blocks that both read "improved
memory management": **112514** ("An **attacker** may … **corrupt kernel memory**";
Marc Newlin/SkySafe, STAR Labs, greenbynox) and **84495 + 112474** ("An **app**
may … **write kernel memory**"; Wang Yu; STAR Labs). Pairing the two isolated
lifetimes with the two blocks by that wording:

- **84495 (+112474)** ← the **tty_ptmx kqops** lifetime gate (app-facing).
- **112514** ← the **IGMP/MLD** deferred-release restructure (attacker/network-facing).

This is an [I] inference from the advisory's own app-vs-attacker distinction. It
is not source-confirmed (no XNU 13432 source; no symbol for either new field or
global) and yields no kernel read/write, disclosure, uid 0, or jailbreak. The two
earlier shared candidates `_ipc_port_dnnotify` and `IOSKMapper::free` remain
excluded as the 84495 site, as do the other §307.4 exclusions.

Artifacts: `lab/tmp_work/screen_out.txt`, `lab/tmp_work/fpair.py`,
`lab/tmp_work/igi_remref.diff`, and [`../STATUS.md`](../STATUS.md) §307.

## KRW-relevance pass over the full 426-function delta — 2026-11-12

The 27.0.1→27.2 delta is 426 changed core-kernel functions. §307 scored it by
mnemonic churn; this pass scores it by **write/lifetime relevance** with
`lab/tmp_work/krwscan.py` (`score = 3·added-range-checks + 2·added-atomics +
1·added-null-guards`, plus the A-side register-indexed load/store count). 161 rows
score > 0; the scanner re-derives §307's ptmx (`atom=2`) and multicast (`atom=3`)
in isolation.

**Exact-key naming.** The macOS 27.0 KDK `kernel.release.t6030` is
`xnu-13432.1.9~1`, one train below iOS A `xnu-13432.2.10~2` (24A446) and iOS B
`xnu-13432.42.3~28` (24B119). Its dSYM carries 80,971 DWARF subprograms; for
functions unchanged between macOS 27.0 and iOS 27.0.1 the mnemonic-multiset key is
byte-identical, so names transfer **exactly** where the earlier transfer only
approximated:

| A (24A446) | KDK symbol | A insns = KDK insns | exact key |
|---|---|---|---|
| `0xfffffff00a4baeac` | `rtm_scrub` (`route.c`) | 171 = 171 | `2348c35303` |
| `0xfffffff00a6fa200` | `fill_procworkqueue` (`pthread_workqueue.c`) | 85 = 85 | `4287449d72` |
| `0xfffffff00a576664` | `pf_normalize_tcpopt` (`pf_norm.c`) | 161 = 161 | `b4e8b23b16` |
| `0xfffffff00a6f754c` | `workq_exit` | 99 = 99 | `641681feb2` |

`_rt_setgate` (A 639 vs KDK 646) and `_in6_tmpifadd` (A 583 vs KDK 615) fail the
exact test and remain approximate.

### Graded results

- **`rtm_scrub` OOB bounds guards [O]** — A `0xa4baeac` (171) → B `0xa4fbe90`
  (188). B replaces a single `cmp/b.ne` with four wrap/OOB guards on the
  `sockaddr_dl` `nlen+alen`-derived pointer (`cmp x1,x8;b.hi`, `subs x1,x8,x20;b.ls`,
  `cmp x0,x22;b.hi`, `cmp x0,x19;b.lo`). Reachability: PF_ROUTE (three call sites,
  all in `rt_msg2`) → entitled/root, not default-app.
- **`fill_procworkqueue` / `workq_exit` refcount race [O]** — A `0xa6fa200` (85) →
  B `0xa73d66c` (200) and A `0xa6f754c` (99) → B `0xa73a95c` (122). B takes the
  proc `lck_ticket`, **retains** the workqueue with a saturated-refcount guard
  (`ldadd` + `-0xfffffff` overflow check; `ldadda #0x1000000` + saturation `cmp`),
  and adds `_os_ref_panic_retain`/`_lck_ticket_contended`. Reachability:
  **app-facing** via `proc_pidinfo(PROC_PIDWORKQUEUEINFO)` (`proc_info.c:1529`);
  A read the workqueue pointer without lock or reference. New member of the
  84495/112474 app-facing candidate set.
- **`pf_normalize_tcpopt` option-length check [O]** — A `0xa576664` (161) → B
  `0xa5b8430` (163). B adds `cmp w12,#4; b.lo` before consuming an option-length
  pointer. Reachability: pf-scrub gated.
- **Multicast/ND6 refcount sweep [O]** — ~15 network input functions gain one
  `ldadd` (refcount release); `_igi_remref`/`_mli_remref`/`_igmp_domifdetach`/
  `_mld_domifdetach`/`_in_purgeaddrs` gain `casa/casl+cbnz`. Same machine as §307.1
  seen from the call sites.

None of these is a kread/kwrite backend: each is a *fix* Apple shipped in 27.2, and
none has a demonstrated controllable allocation, index, or free. Standing verdict
unchanged: `target proof: CLOSED`, `kread backend: NONE`, `kwrite backend: NONE`,
no kernel read/write, no uid 0, no jailbreak. `fill_procworkqueue` is the natural
next target for the existing `wdqrace` device oracle.

Artifacts: `lab/tmp_work/krwscan.py`, `lab/tmp_work/ios_mac_delta_intersect.json`,
`lab/tmp_work/fpair.py`, and [`../STATUS.md`](../STATUS.md) §308.

## Tooling audit: 391 Python tools, 211 findings to zero — 2026-11-12

Static audit of the whole tooling tree (`sptm-resources`, 391 files after excluding
the extracted KDK/xnu trees, plus 31 shell scripts), because the §304–§308 passes
relied on these tools and none of them had been checked as a set.

- `ast.parse`: 0 errors. `bash -n`: 0 errors. `pyflakes 3.4.0`: **211 findings in
  117 files → 0**. New import-preamble execution (path setup + imports only, fresh
  subprocess, repo root): **25 files that could not import → 0**.
- Real breakage fixed, not style: `elimination_verify.py` and five other `lab/kc`
  tools imported `lab/` modules with only `lab/kc` on the path; `jpeg_funcs.py`
  carried `/Users/USER/...`; `jpeg_stub_resolve.py`/`jpeg_fn_disasm.py` opened the
  kernel relative to the cwd; `dbg6.py` ended in a stray `EOF`; `debug_canon.py`
  used an unloaded B kernel; `probe_types.py` shadowed its imports and computed a
  slice through a `if False` fallback; `firmware_ai.py` was Python 2 with a
  hardcoded Gemini key, a malformed URL and a wrong response path.
- KDK paths are no longer hardcoded: `lab/kc/kdk_paths.py` resolves
  `KDK_DIR`/`KDK_KERNEL`/per-version overrides and derives the dSYM from the same
  basename, so the kernel and its symbols cannot diverge.
- Registry: `tools/static_audit.py` reruns all four checks (syntax, pyflakes,
  imports, shell) with the vendor/Jython exclusions documented in the file.

Regression after the edits: `fpair` reproduces `rtm_scrub` 171→188 with the same
first hunk; `krwscan` reproduces the §308 ranking (top score 52); the 11-07 panic
still classifies `112477-class` and the 11-09 `VTDraw` pull still `unparseable`.
No kernel claim moves: `target proof: CLOSED`, `kread backend: NONE`,
`kwrite backend: NONE`, no kernel R/W, no uid 0, no jailbreak; the device replay
(`run_ptmx_session.sh`) is still waiting on the phone. Details in
[`../STATUS.md`](../STATUS.md) §309.

## Kread/kwrite backend: the verification gate lands, no primitive — 2026-11-12

The standing verdict says `kread backend: NONE`, but until now nothing in the
tree could *distinguish* a real backend from a fabricated one. The SPTM wire
protocol answers every request with a single 8-byte number, and
`lab/staging_mock_server.py --simulate-kern` already returns
`0xDEADBEEFCAFE0000 | addr` for a kread and `0` for a kwrite. A returned
number is therefore not evidence of kernel memory, and `has_kernel_rw` was
`rw_backend is not None`, i.e. satisfied by attaching the mock.

**The gate.** `lab/krw_validate.py` declares a backend `KREAD_VERIFIED` only
when the answers satisfy properties that cannot be produced without walking
live kernel memory of *this* process:

1. `kernproc` reads as pid 0 with a canonical `le_next`;
2. `allproc` walks hop by hop, every hop landing on a plausible pid, and
   terminates at the pid the peer reports for itself (new op `0x0B`
   `SELF_INFO`, reply `(pid << 32) | uid`);
3. `*(proc->p_list.le_prev) == proc` at that node — the doubly-linked
   invariant, which constant and echo fakes cannot satisfy past one hop;
4. `proc -> proc_ro -> ucred` dereferences to a ucred whose `cr_uid` equals
   the reported uid;
5. the distinct pointers in the chain are pairwise distinct.

Offsets come from `--offsets-json` and fail closed: a missing `kernproc` or
`proc_p_pid` aborts rather than falling back to a guess, so a wrong file
yields `NOT_VERIFIED`, never a false positive.

**Measured, both directions.**

- `python3 lab/test_krw_validate.py` — 14 tests pass. The fabricators
  (mock `0xDEADBEEF|addr`, address echo, constant pointer, all-zero, random
  canonical pointers, and a structurally perfect chain with a wrong `cr_uid`)
  are all rejected; a simulated genuine kernel is accepted at 2 hops. The
  positive control is what makes the negative results meaningful.
- Live app on the simulator (iOS 26.5, freshly built): `SELF_INFO` returns
  `pid=92871 uid=501`, then `kernproc` returns "peer reports no kernel
  primitive" → `NO_BACKEND`, exit 3. The app is telling the truth.
- Mock over the wire: rejected at `kernproc` with
  `pid=3405693216 le_next=0xdeadbeefcafec000`, exit 2.

**Wiring.** `SPTMBypass.has_kernel_rw` now requires
`backend.verified`, which only `arm_kernel_rw()` sets after a passing gate;
`_require_kernel_rw()` enforces the same condition, so `KernelElevator`,
stage C and stage D refuse an attached-but-unproven backend instead of
consuming fabricated reads. `arm_kernel_rw()` runs from stage dispatch when
`--offsets-json` is present.

**Incidental, and it closes a question:** the iOS Simulator is not an
emulated phone. A process spawned in it reports
`Darwin 27.2.0 ... root:xnu-13432.41.4~25/RELEASE_ARM64_T8142` — byte-identical
to the host — and the same `kern.sptm.boot_timestamps.sptm_init` value
(`104414009`), so it is the *same* kernel instance, with SPTM active, not a
copy. Kernel R/W "on the emulated iPhone" would therefore be kernel R/W on
this Mac against a build that is post-fix relative to the A→B diff, not
against the iOS target. The simulator cannot serve as a kread/kwrite testbed
for this program; the device-side replay remains the only honest path.

Standing verdict unchanged: `target proof: CLOSED`, `kread backend: NONE`,
`kwrite backend: NONE`, no kernel read/write, no uid 0, no jailbreak. What
changed is that the claim is now falsifiable: the backend is armed only by a
passing gate, and the gate is proven to reject the fabrication the tree can
already produce.

Artifacts: `lab/krw_validate.py`, `lab/test_krw_validate.py`,
`lab/krw_offsets.example.json`, `lab/staging_mock_server.py` (`SELF_INFO`),
`JBApp/Agent.swift` (`0x0B`), `sptm_jb.py` (`SPTM_SELF_INFO`,
`arm_kernel_rw`, `has_kernel_rw`).

---

## Logic audit of the tooling (2026-11-12)

Full record in `STATUS.md` §310. Summary of what a static pass over the whole
tooling tree found, aimed at the one failure mode that matters here: a tool that
**reports a result when the work did not happen**, or drops a real result.

**New tool.** `tools/logic_audit.py` — AST analyzer, ~20 checks, reuses
`static_audit`'s exact `walk`/`ROOT`/`EXCLUDE_DIRS`/`is_jython` so the two audits
cover the identical scope (401 `.py`; `static_audit` also covers 37 `.sh`).
Exits 1 on any HIGH. Final run: 391 findings.

**Confirmed defects, fixed:**

- `lab/kc_linkedit_layout.py` — `if plist_end is None:` reported a failure but
  did not return, then fell through to `f"{None:#x}"`, which raises
  `TypeError: unsupported format string passed to NoneType.__format__`. On the
  failure path the process aborted before the verdict and the four later checks
  never ran; the padding check silently evaluated `data[:SYM]`. Fixed with an
  else-guard. The fixed verifier on the real 67 MB `lab/kc/kernel.decompressed`:
  `All checks passed`, exit 0.
- `lab/krw_validate.py` — `is_tagged_ptr` listed `0xFFFF` twice
  (`KERNEL_TOP == 0xFFFF`); now `frozenset((KERNEL_TOP, 0xFFFE))`, and an unknown
  prefix fails closed.
- `lab/krw_validate.py` — `Offsets.load` used `int(raw[k])`, so JSON `true` → `1`
  and `288.5` → `288`; replaced with strict `as_int()` rejecting bools/fractions.
- Error paths narrowed so a real failure cannot read as a negative:
  `lab/app_wedge_check.py` (×3), `lab/content_fuzz_kernel_surface.py` (×1),
  `lab/avcfuzz.py` (×2), `lab/kc/fn_strings.py`, `lab/classify_112474_crash.py`.
- **Cross-process contract bug:** `lab/classify_112474_crash.py` printed
  `HIT112474: YES` for `n_hit or n_adj` but exited `2` only for `n_hit`.
  `lab/run_ptmx_session.sh` keys its summary on exit `== 2`, and its documented
  success range (`0xfffffff00a7a38a0-0xfffffff00a7a3f10`) includes
  `PTMX_ADJACENT` — so a ptmx-adjacent fault logged `YES` yet made the driver
  write `**HIT112474: no**` (a false negative). Fixed by computing the verdict
  once and using it for both print and exit; pinned by 3 new
  `Classifier112474VerdictAgreementTests` (100 tests pass). The AST checks
  cannot see a classifier-exit-code ↔ shell contract; this was found by hand.
- **`lab/run_h1_campaign.sh`** wrote its summary with a literal
  `**HIT84495: no**` *before* running the classifier, so a pulled panic that
  classified `HIT-84495` still produced a summary saying `no`. Fixed to classify
  first and key the summary on the exit code, like `run_84495_session.sh`.
- **`lab/run_kern_hunt_forever.sh`** piped its lead report through `rg`, which is
  not installed — the loop's log only ever got `rg: command not found` and the
  real lead output was discarded. Replaced with POSIX `grep -E` (the only `rg`
  use across the 37 shell scripts).
- **`lab/tmp_work/find_sptm_refs.py`** bounded a **file** offset (`fo`, from
  `kc_rebase.walk_fixups`'s `{fileoff: raw64}`) by the segment's `vmsize`
  instead of `filesize`, so an offset in a segment's zero-fill tail — or one
  belonging to a later segment that starts inside an earlier segment's larger
  `vmsize` — mapped to a **wrong VM address**, corrupting a `HIT` line's `vm=`.
  Now keeps and uses `filesize`.
- **`lab/kc/scan_discarded_csel.py`** matched the base register by substring
  (`f"[{src}" in op`). Register names are numeric suffixes, so `[x1` matched
  `[x10` and `[x3` matched `[x30` — a csel into `x1` followed by a load through
  `x10` was written to `results/discarded_csel_stores.txt` as a hit (a false
  positive in a finding-input file). Now delimiter-bounded (`_uses_base`), and
  an index register (`[x11,x1]`) is correctly not a base use. Pinned by 4 new
  `DiscardedCselBaseMatchTests` (104 tests pass).
- **`lab/kc/xref_scan.py`** declared and documented `find_refs(window=32)` but
  never applied the bound: the per-register adrp map was unbounded and never
  invalidated, so an `add` far from its `adrp` (register already reused) could
  match a stale page and add a false reference site / wrong function
  attribution. The tree's correct form (`probe_refs.adrp_add_sites`) uses a
  4-instruction window. Fixed by carrying the adrp index and matching only
  within `window`; interleaved setups still resolve. Pinned by 3 new
  `XrefScanWindowTests` (107 tests pass).
- **`lab/kc/semdiff.py`** blanked the address-derived immediate of
  `add xN, xAdrp, #off` only when operands[0] (the *destination*) was a known
  adrp page — the page lives in the *source*, operands[1]. So only the
  `add x8, x8, #off` self form was normalised; `add x1, x8, #off` (the common
  "pass the string address as an argument" form) kept its raw offset, marking a
  function whose referenced object moved within its page as semantically
  changed with identical logic — inflating `patch_hunt_sem.json` and the
  `scour_diff_security.py` candidate list. Fixed to read the source from
  operands[1]. Pinned by 4 new `SemdiffAdrpSourceTests` (111 tests pass).
- **Register-literal substring tests (5 sites: `verify_ghidra_leads.py` ×3,
  `ipc_port_request_table_scan.py`, `ipc_port_plus0xc_trace.py`)** — the same
  class as `scan_discarded_csel.py`. `"x12" in op_str` matched the immediate
  `#0x12` (so a store with base `x1`/`disp 0x12` read as "store through x12" —
  this could set `verify_ghidra_leads`' `bug_shape`), and `"w2"` matched
  `w20`–`w29`. Fixed with one shared whole-token matcher, `lab/kc/regtok.py`
  (`(?<![0-9A-Za-z_])<reg>(?![0-9])`), with a self-test and `RegTokTests`.
- **`lab/kc/fn_band_diff.py`** — the module that exists to find "a newly inserted
  guard dominating a register-indexed store" had the shape inverted: `gs` paired
  the guard with *any* store via a hand-enumerated list that could not match
  `strb`/`strh`/`strd` (the `\b` after `str`), producing 190 guard→store hits on
  158 real kernel pairs that were **all** stack spills, and it required the store
  to be inside the inserted hunk — so a guard inserted in front of a pre-existing
  indexed store (the actual shape) was a silent false negative. Its
  `report(lookahead=6)` parameter was never used. Fixed on `isa_mnem.is_store`
  plus a register-index operand test, with full-B-stream lookahead bounded by
  `lookahead`. Re-measured: 190 → 0 spurious hits. Pinned by 6 new
  `FnBandDiffShapeTests` (121 tests pass).
- **`lab/kc/audit_mnem_sets.py`** claimed to measure the hand lists that
  scanners "still carry" from verbatim copies, but all eight scanners have since
  migrated to `isa_mnem` — so a re-run reported a false-negative surface for
  fixed code (a false finding in the audit's own evidence). It also printed
  `legacy-not-covered` as `legacy - pred`, the exact negation of the extra
  count, i.e. always negative under an "expect 0" label. Now each entry names its
  scanner and live predicate; `scanner_state()` reads the live source and prints
  MIGRATED/STILL PRESENT, counts are labeled historical when migrated, and
  `legacy-not-covered` prints the real `missed` count. Re-run: all 8 MIGRATED,
  all 0.
- **`lab/kc/vtable_of.py`** named a vtable slot from the nearest preceding
  symbol without checking the pointer was inside that vtable. Measured on
  24A446: **52,439 of 431,693** function pointers (12.15%) got a slot beyond
  their vtable's extent — e.g. a 15-slot `OSIterator::MetaClass` vtable
  "containing" slot 21. Fixed by walking the array (`vtable_extent`: empty or
  `__text`-decoding slots, clamped at the next vtable symbol, trailing empty
  slots trimmed) and printing `slot N` only when the pointer is inside.
  Re-validated: the measured examples now report `inside=False`; a genuine slot
  still reports `inside=True`. Pinned by 5 new `VtableAttributionTests`
  (126 tests pass).
- **`lab/kc/reach.py`** built call-graph edges from *every* 4-byte word in the
  file matching the B/BL mask, so data words became phantom callers (measured:
  18,380 outside `__text`, 2,453 in no region at all on 24A446) — a false
  "who calls this" finding. `_fo()` also returned `0`, a valid file offset, for
  an unmapped VA, naming the first kext's first function for any address outside
  the image. Fixed to require `__text` for a caller and return `None` from
  `_fo`. Verified: edges 819,271 → 798,438, parent PCs outside `__text` = 0,
  `fn_of(0x1) → (None, None)`. Pinned by 3 new `ReachGraphTests` (129 tests
  pass).
- **`lab/kc/uc_mem_surface.py`** read a fixed slot count from a vtable with no
  bound, so `diff_slot`'s `sl[178]` on a 168-slot vtable (`IOAcceleratorES`)
  read ten slots past the array and printed the unrelated `sigreturn+0x1764` as
  a display `OVERRIDE`. Fixed by bounding on the shared `vtable_of.vtable_extent`
  and reporting a too-short vtable as `no-slot`. Re-measured: the false override
  is gone, the 8 genuine overrides are unchanged. Pinned by 2 new
  `VtableSlotBoundTests` (131 tests pass).
- **`lab/kc/idxstore_coverage_probe.py`** reported a coverage gap the scanner
  does not have: it filtered observed stores with `startswith("st")` and
  compared against the historical `STORE_MNEMONICS`, printing the SVE/SME family
  (`st1b` ×161, `st1h` ×70, `st1w` ×33, `st1d`, `st1q`, `st2w`, `st4b`, `st4w`,
  `stnt1b`, `stnt1d`) as `MISSED (present, not scanned)`. The scanner it probes
  (`openable_idxstore`) delegates to `isa_mnem.is_store`, which scans them, so
  the finding was false. Fixed to use the live predicate and label the
  comparison historical. Pinned by 2 new `IdxstoreCoverageProbeTests`
  (133 tests pass).
- **`lab/kc/candidate_triage.py`** gated its `atomic_kinds` classification on a
  hand-enumerated 38-entry `RMW` set, while the live predicate
  `isa_mnem.is_atomic_rmw` recognises **103** more (`ldeor` family, all
  byte/halfword forms `ldaddh`/`swph`/`casah`/…). A missed atomic made
  `atomic_kinds` return an empty set for a body that does contain one, which
  feeds the `eliminated` verdict ("no RMW atomic") and the lifetime
  strong/weak-atom split. Measured on the 426-row matrix: row
  `0xfffffff00a738134` carries the missed halfword `ldaddh` and reported
  `atomics=""`; it now reports `refcount-dec`. Full diff: 1 row's `atomics`
  changed, 0 verdicts changed. Fixed to use the live predicate. Pinned by 3 new
  `CandidateTriageRmwSetTests` (136 tests pass).
- **`lab/kc/plane_region_consumers.py`** and **`plane_geometry_consumers.py`**
  filtered loads with the hand list `("ldr", "ldur", "ldrsw", "ldp", "ldpsw")`,
  omitting `ldrb`/`ldrh`. A halfword/byte load of the inspected field really
  occurs: `ldrb w27, [x28, #0x34]` at `0x9c420cc` reads
  `DataRegionBytesPerSlice`, subtracts 1, and feeds `adds x23, x10, w11, sxtw`.
  `plane_region_consumers.py` therefore printed
  `only the validator consumes the fields: True` and exited 0, falsely clearing
  the F1OOB wrap field; `plane_geometry_consumers.py` undercounted (loads
  442→464, arithmetic feeds 14→15). Fixed to gate on `isa_mnem.is_load`.
  Pinned by 2 new `PlaneConsumerLoadPredicateTests` (138 tests pass).
- **`lab/kc/wsA_indirect.py`** `sink_scan` gated on a hand 13-entry `STORE`
  set, blind to the atomic-RMW family (`ldadd`/`cas`/`swp`) and ordered stores
  (`stlr`/`stlur`) that write memory through a pointer. Reproduced pre-fix vs
  fixed over the shipped target set: **20** sink rows added, **0** removed
  (`casa`/`casl` through pointer arguments, `ldadd` through `[x0]`, `stlur`
  through a loaded pointer), 301 sites' `new_sinks` changed. The tool's own
  summary counter does not reveal the miss. Fixed to gate on
  `isa_mnem.is_store(m, ins.op_str)`. Pinned by 3 new
  `WsASinkStorePredicateTests` (141 tests pass).
- **`lab/sptm_ref.py`** documented an `adrp+ldr` reference form that was dead
  code: `ins.mnemonic in ("add", "ldr") and len(ins.operands) >= 3`, but
  capstone gives `ldr xD, [xN, #off]` two operands, so the branch never fired.
  SPTM 27.0.1 `__text` has **884** adrp+ldr pairs; measured against its
  `__cstring` set, 0 reference a cstring (latent on that image), but the path
  was unreachable by construction. Fixed to resolve direct-string reads and
  literal pointer slots for scalar loads. Also fixed the script's missing
  `lab/kc` `sys.path` entry (`import isa_mnem` failed at startup) and guarded
  the `skipdata` `.byte` pseudo-instruction (id 0), whose `.operands` raises
  `CS_ERR_SKIPDATA`. Pinned by 4 new `SptmRefAdrpLdrTests` (145 tests pass).

**Audit closed.** Remaining hand-enumerated sites were measured against the live
predicates on the real input and are deliberately left unchanged:

- `uc_size_audit.py` / `uc_flow_audit.py` args-field load list — 88/88 loads of
  `[x2, #ARG_FIELDS]` in the audited IOSurface kext are inside the hand list;
  `is_load` would add atomic-RMW shapes whose memory operand is not at index 1,
  which the tag-propagation code would mis-tag.
- `iosurface_purge_gate.py` `startswith("ldr")` at `+0x2b8` — 1/1 occurrence is
  `ldr*`; `0x2b8` is outside `ldur`'s ±255 range.
- `ipc_port_plus0xc_trace.py` `startswith("str")`/`startswith("ldr")` at `+0xc`
  — 0 forms outside the proxies across the 8 Site2 caller functions.
- `necp_tlv_stores.py` — the tuple is a display allowlist; stores gate on
  `isa_mnem.is_store`.
- `fn_adjudicate.py` ldr guard — identical to `DS._scalar_load` on the kernel
  (31516 / 0 / 1).
- `wsA_indirect.py` `writes()` — `STORE` redundant with `startswith("st")`;
  `find_copyish` — hand list and live predicate both select 259 functions.
- `ipc_port_request_table_scan.py` `fn_site2_discarded_bounds` x12 gate — hand
  `("ldr","str")` scores 29 functions; live predicates add 10, all `fp=False`
  (`ldp`/`stp`/`stur`/`casa`/`ldrb`/`strb` only), so the fingerprint admission
  gate loses nothing.
- `uc_size_audit.py` / `uc_flow_audit.py` store-size classes — 18 atomic/
  ordered IOSurface stores outside the ladder (`cas`×6, `ldadd*`×9, `stlr`×2,
  `ldsetal`×1); none has base `x2`, the args-buffer register.
- `idxstore_sve_delta.py:77` `startswith("st")` — intermediate predicate under
  measurement; `FIXED_PRED` is `isa_mnem.is_store`.
- `verify_ghidra_leads.py:206` exact `ldr` + `w2` — shape probe, display-only
  (`w2=?`, no boolean); 13/13 Site2 callers use plain `ldr`, 0 other forms.
- `disasm.py` — page-register resolution is comment-only.
- `lab/tmp_work/*` — scratch.

- **`tools/logic_audit.py`** — analyzer self-defects: `_check_mixed_return` used
  `ast.walk`, so nested helpers' returns were credited to the enclosing
  function (4 of 5 `mixed-return` findings false: nested `align` in
  `macho_wrap.main`, `size_of` in `dsc_delta_any.main`, `one`/
  `store_size_local` in `uc_flow_audit.analyze`, `emit` in
  `avcfuzz.mutants_for_base`). `visit_ExceptHandler` also called
  `generic_visit` twice, emitting handler-nested findings twice (fixture-proven;
  latent on this tree). Added `walk_no_nested_scopes()` for `mixed-return`,
  `return-in-finally`, `vacuous-test`, and `body_reassigns`. **404 → 398.**
- **`tools/angr_diag.py`** — `step = vx["size"] or 4` turned a real 0 into 4, so
  the zero-size VEX guard could never fire and a malformed lift could still end
  `AGREE`. Fixed; `AngrDiagStepGuardTests` (2 tests).
- **`lab/chain_run.py`** — the final `exploit_core.py --plan` child's status was
  discarded, so a failed refresh left a stale `results/chain_plan.json` while
  exiting 0. Now checked and propagated; removes the lone
  `subprocess-no-check`.

Final: `static_audit` clean (402 files, 37 shells); `logic_audit` **404
findings**, no net-new (the one new finding was a vacuous test I had just
written, now fixed); `test_scanner_tooling.py` **145 pass**;
`lab/test_krw_validate.py` **19 pass**; pyflakes clean on all changed files.
Verdict unchanged: no kernel R/W, no uid 0, no jailbreak.

**Post-fix verification.** `logic_audit` **398 findings** (404 − 4 false
`mixed-return` − 1 `or-fallback` from the dead `or 4` − 1 `subprocess-no-check`);
`test_scanner_tooling.py` **147 pass**; `lab/test_krw_validate.py` **19 pass**;
`static_audit` clean (402 files, 37 shells); pyflakes clean. Reviewed and left:
the 2 `except-return-default` are `regnum`/`_regnum` helpers whose `None`
sentinel can never equal an integer register number; the 119 `or-fallback` are
display labels, numeric sentinels where absent == 0, alternative-key chains,
container defaults, or `__TEXT_EXEC or __TEXT`; `mask-32` is a `%08x` display
inside a < 4 GiB image; the remaining `mixed-return` is the `dt_debug` bail-out.

Also completed this pass: an endianness audit (little-endian `<` dominates;
the seven `>` sites are the big-endian Resource Manager fork in
`decmpfs_sweep.py` and the bplist trailer in `kc_linkedit_layout.py` — correct
by format spec, no kernel struct parsed big-endian), and a shell-driver sweep
(no unquoted comparisons, no `$?` misuse, `bash -n` clean on all 37 scripts).
- Hygiene: `lab/jb/mkrepo.py`, `lab/jb/install_deb.py`,
  `lab/jb/root/bin/install_deb.py`, `lab/test_krw_validate.py`.
- 5 regression tests added to `lab/test_krw_validate.py` → **19 pass**.

**Defects in the analyzer itself** (the same class it hunts, found by reading its
output): tuple-truthiness (`return False, ""` read as success), `sp\b` matching
`disp`, `asyncio.run` misread as `subprocess.run`, `self.skipTest` not treated as
a terminator. Each fixed. After narrowing, `except-return-success` reads **0**
(all 11 initial hits were false positives).

**Reviewed, not fixed:** 23 broad capstone-operand handlers (12 `pass` + 11
`continue`) that can only mask a bug into a false negative — no confirmed logic
error, so not churned; 120 `or-fallback` (display + correct `or 0` defaults);
1 `mask-32` (a `%08x` display); the shell `|| true`/`cd` patterns (the `cd`
sites all have `set -eu` before them).

**Standing verdict unchanged:** `target proof: CLOSED`, `kread backend: NONE`,
`kwrite backend: NONE`; no kernel read/write, no uid 0, no jailbreak. Tooling
only — and the kread gate is now *stricter*, not looser.

### C / Swift / ObjC surface

The Python tooling is the finding-producing surface, but "everything" includes
the app-side C/Swift and the generated PoCs (15 `.c`, 16 `.h`, 42 `.swift`,
6 `.m`). Audited separately.

- `clang -Wall -Wextra -fsyntax-only` (iPhoneOS27.1 SDK, arm64) is clean on
  `JBApp/KFuzz.c`, `FaultTrap.c`, `ShadingProbe.c`, `FramePointerHelper.c`
  except unused-parameter warnings; the host parity test builds and prints
  `PASS`.
- `JBApp/FaultTrap.c` checks an armed flag before claiming a fault and re-raises
  otherwise — an unrelated signal cannot be logged as caught. Correct.
- `JBApp/KFuzz.c`'s oracle (`kfz_bufs_check` + `kfz_confirm_oob`) re-runs with
  pointers at offset 0 and sizes at the full length before counting a guard
  trip, so its own boundary construction cannot fake an OOB. One latent
  mislabel: the USERFAULT path logs `hard=4` while `hard` is otherwise the guard
  bitmask; no tool parses the `.hits` file, so nothing mis-buckets today.
- `JBApp/ShadingProbe.h`'s `sp_fake_page_changed` keys the slot signature off
  slot parity, matching the filler — the fix for the historical false positive,
  pinned by the parity test (fresh page `changed=0`, one-byte poke `changed=1`).
- The three Swift force-casts are guarded/safe; `Agent.swift`'s `selfInfo` anchor
  is `(pid << 32) | uid`. Generated PoCs fail loudly at build (iOS-unavailable
  APIs), not silently; the f1oob confirm test cannot fire spuriously.

## On-device re-test — rebuilt helper (27.0.1 / 24A446)

Rebuilt and reinstalled `com.sptm-lab.SPBYHelper2`; the live process is the new
bundle (pid 557, bundle container `1D8CA17F-E0BE-4B1D-A245-435C872B4E53`, data
container `F913C4DA-7415-4FBD-8A6B-326B99FEBAB0`). All commands ran through the
built-in interpreter (`/bin/sh` still `posix_spawn EPERM`).

- **Readiness:** `krwprep status` → `target proof: CLOSED`, `kread backend:
  NONE`, `kwrite backend: NONE`.
- **Sandbox:** `krwprep sandbox` → uid 501, own Documents RW, `/var/root`
  errno=1, `/System/Library` public-read, "measurement only; no sandbox bypass".
- **kread probe:** stage B is the in-app stub (magic `0x53504259`); the TXM
  handoff gate returns `0xe0000002`, not a kernel stub.
- **uid 0:** `setuid(0)` rc=-1 errno=1; `getuid()` 501. `tryroot` reproduces
  this for setuid/seteuid/setreuid, denies `/var/root` (errno=1), and gets
  `task_for_pid` kr=0x5 with no port.
- **Leak:** `krwprep leak 3` samples=3; kernel-shaped qwords 5 (an earlier run
  on the same build: 73); stable-same-offset=0 → unstable/absent, gate CLOSED.
- **Race:** `krwprep race ipc 30 4` 21,488 calls, 21,486 KERN_SUCCESS, 2
  KERN_INVALID_NAME; process survived; the tool's own verdict is "survival or
  KERN_SUCCESS is not kread/kwrite". The targeted `ipc1` variant (30s cap) did
  56 entry-table grows to 68,266 entries and 2,705,059/2,706,072 KERN_SUCCESS
  notify calls, and also survived.
- **Post-race state:** `portcount` → `table_size=68,266 in_use=322
  headroom=67,944`; the table stays grown but live entries were released (no
  port leak), and `krwprep status` still reads CLOSED/NONE/NONE. `uname -a` is
  `xnu-13432.2.10~2` / `RELEASE_ARM64_T8110` / `iPhone14,6`.
- **Formal gate:** `krw_validate.py` now loads the complete resolver output
  (`kernproc_offset=0xc6b108`, `kernel_base=0xfffffff007004000`,
  `proc_p_pid=0x60`), gets `self_info` pid=557 uid=501 (pre-reinstall build),
  then fails at `kernproc` with "peer reports no kernel primitive" →
  `NO_BACKEND`, exit 3.
- **Install tooling:** `install_spby.sh`, `push_spby.sh`, and
  `watch_unlock_oracle.sh` hardcoded a stale DerivedData hash; all now call
  `lab/xcode_app_path.sh`, which derives `TARGET_BUILD_DIR`/`WRAPPER_NAME`
  from `xcodebuild -showBuildSettings` (push/watch keep `SPBY_APP_PATH` as an
  override, and all three forward `SPBY_UDID`). End-to-end reinstall: `BUILD
  SUCCEEDED`, container `2AC9AF96-73E5-41D7-91C2-E504B4C0C1E0`, PID 646, helper
  serving; `krwprep status` reads CLOSED/NONE/NONE; gate `self_info` pid=646,
  then `kernproc` `NO_BACKEND`, exit 3. Pinned by 3 new
  `InstallScriptBuildPathTests`.

**Tooling:** `lab/kc_offsets.py` now (a) accepts both the documented
`{name: address}` symbol map and the lab's inverted `{address: name}` artifact,
(b) emits `proc_p_pid` and the 27.0.1 `kernproc` global, and (c) emits the key
aliases `krw_validate.py` reads. `kernproc` was located in `task_init` @
`0xfffffff00a283d74` and cross-checked against the 27.0.1 KDK t8142: identical
`zone_create_ext → zalloc_ext` sequence, xref fingerprint 970/320/6 vs
1054/322/6 for `kernproc`/`kernel_task`/`proc_task_zone`. The offset is
link-time and still needs the boot slide for a live backend; none exists here.

**Verdict:** no kernel R/W, no uid 0, no jailbreak. `target proof: CLOSED`,
`kread backend: NONE`, `kwrite backend: NONE`.

## CVE-2025-43520 (ClearSword/DarkSword) closed on 24A446 — 2026-11-12

**Status: contradicted for this build.**

The public iOS 26-era kernel R/W chain races `cluster_write_contig` /
`cluster_read_contig` after `vm_map_get_upl` and gets an OOB read/write when
the returned UPL is not physically contiguous. The fix is a
`UPL_PHYS_CONTIG` re-validation on the returned flags. 24A446 has it on both
paths.

Exact image `kernel-24A446.decompressed`, `com.apple.kernel`,
`__TEXT_EXEC.__text` @ `0xfffffff00a1f1000` size `0x8930d8`. Bounds from
LC_FUNCTION_STARTS: `cluster_write_contig` `0xfffffff00a3f8eec..0xfffffff00a3f95dc`
(`0x6f0`), `cluster_read_contig` `0xfffffff00a3ff550..0xfffffff00a3ffc98`
(`0x748`), `cluster_io_type` `0xfffffff00a3f8cd8..0xfffffff00a3f8eec` (`0x214`).

```text
write:
0xfffffff00a3f9158  bl    #0xfffffff00a33e518        ; vm_map_get_upl (x7=0x14 VM_KERN_MEMORY_FILE)
0xfffffff00a3f915c  cbnz  w0, #0xfffffff00a3f9404    ; kret -> EINVAL
0xfffffff00a3f916c  tbz   w8, #1, #0xfffffff00a3f93f8 ; !(flags & UPL_PHYS_CONTIG) -> EINVAL
0xfffffff00a3f93fc  mov   w28, #0x16                 ; EINVAL

read:
0xfffffff00a3ff7e8  bl    #0xfffffff00a33e518        ; vm_map_get_upl
0xfffffff00a3ff7ec  cbnz  w0, #0xfffffff00a3ffc0c
0xfffffff00a3ff7fc  tbz   w8, #1, #0xfffffff00a3ffc00 ; -> w28 = 0x16
```

UPL creation flags: `0x164d` write (`0xa3f9064`), `0x164c` read
(`0xa3ff6dc`). `UPL_PHYS_CONTIG` is bit 1, matching the `tbz w8, #1` test.
Public xnu `main` `bsd/vfs/vfs_cluster.c:6262` carries the same
`if (upl_flags & UPL_PHYS_CONTIG)` check, so the shipping kernel is already at
the fixed shape.

Reachability is also gone: `cluster_io_type` (`0xfffffff00a3f8cd8`) only ever
stores `IO_UNKNOWN` (0), `IO_DIRECT` (1), `IO_COPY` (3) — never `IO_CONTIG`
(2) — after querying with `UPL_QUERY_OBJECT_TYPE`. The dispatcher
`0xfffffff00a3f815c` reaches the contig body at `0xa3f83c4` only for value 2,
and `bl_callers.py` shows the contig write site has exactly one caller
(`0xa3f814c`) while the read contig call site `0xa3fcf94` has none. The
`IO_CONTIG` arm is dead code on this build.

**Effect:** the ClearSword/DarkSword primitive is not available on 24A446; the
candidate is removed from the live set. kread/kwrite remain `NO_BACKEND`.

## ANE A2 mapping-gate correction — 2026-11-12

This append-only section supersedes the earlier null-reference wording in the
linked 2026-11-08 ANE note. On 24A446, the `ANE_DoProgramCreate` wrapper at
`0xfffffff008a039e4` checks the exact outer sizes `0xd88` and `0xe8`, then
branches to `0xfffffff0089fca98`. The helper passes the two user-structure
fields directly as descriptor addresses and passes the session task from the
client object:

```text
0xfffffff0089fcb5c  ldr x1, [x21]          ; structureInput[0]
0xfffffff0089fcb60  ldr x2, [x20, #0x30]   ; client task
0xfffffff0089fcb68  bl  0xfffffff0089fcda8
0xfffffff0089fcb70  ldr x1, [x21, #0x10]   ; structureInput[0x10]
0xfffffff0089fcb74  ldr x2, [x20, #0x30]   ; same client task
0xfffffff0089fcb7c  bl  0xfffffff0089fceb0
```

The two `ScopedMMap` constructors call the imported
`IOMemoryDescriptor::withAddressRange` with `(userVA, 0xd88, 0x20003,
task)` and `(userVA, 0xe8, 3, task)`. Their prepare/map-return paths are
present in both A446 and the symbolized KDK. The wrapper's pre-core gate is
the following helper, called after each map object's virtual-address accessor:

```text
0xfffffff0089fcfd4  mov  w19, #0x2c2
0xfffffff0089fcfd8  movk w19, #0xe000, lsl #16
0xfffffff0089fcfdc  cbz  x1, 0xfffffff0089fd028
0xfffffff0089fcfe4  cbz  x2, 0xfffffff0089fd028
0xfffffff0089fd028  mov  x0, x19
                     ret
```

If either virtual address is zero, this helper returns `0xe00002c2` before
calling the downstream core. That is a confirmed possible source, not a
unique attribution of the live receipt. When both addresses are nonzero, the
helper calls the A446 downstream core at `0xfffffff0089c5828`, which has its
own exact-code return path:

```text
0xfffffff0089fd014  bl   0xfffffff0089c5828
0xfffffff0089c5a80  mov  w22, #0x2c2
0xfffffff0089c5a84  movk w22, #0xe000, lsl #16
...
0xfffffff0089c5b2c  mov  x0, x22
0xfffffff0089c5b4c  retab
```

Thus the live `0xe00002c2` is consistent with either the wrapper's zero-map-
VA branch or a later core failure. The user-client receipt does not expose
map statuses, returned map addresses, or a call trace, so it cannot select
between those sources. The direct-user-VA correction remains established;
the unique live return source and a pre-parser failure do not.

Fresh MiPhone receipts on build `24A446`, uid 501, matched the external
negative result but did not identify which of the two static return sources
was taken:

```text
anepdesc type=1, exact dlen=0xd88 plen=0xe8 -> 0xe00002c2
anepdesc type=4, exact dlen=0xd88 plen=0xe8 -> 0xe00002c2
aneoob type=1: sel0=0, IOSurface buffers, sel2=0xe00002c2
aneoob type=4: sel0=0, IOSurface buffers, sel2=0xe00002c2
aneoob type=1 mem=anon inner=zero -> sel0=0, sel2=0xe00002c2
aneoob type=1 mem=anon inner=va   -> sel0=0, sel2=0xe00002c2
aneoob type=4 mem=anon inner=va   -> sel0=0, sel2=0xe00002c2
```

No selector-2 call produced a program object, so B5/PIBMI remains untested.
The formal validator was also re-run against the exact 27.0.1 offsets:

```text
backend 127.0.0.1:5350 offsets=kc_offsets.py
  [PASS] self_info — pid=646 uid=501
  [FAIL] kernproc — peer reports no kernel primitive
  verdict: NO_BACKEND
validator_rc=3
```

`python3 lab/test_krw_validate.py` passed all **19** tests, while the helper
continued to report `target proof: CLOSED`, `kread backend: NONE`,
`kwrite backend: NONE`, and uid/euid/gid 501. This corrects the static
interpretation only; the ANE candidate remains blocked and the standing
verdict remains **no validated kernel R/W, no uid 0, and no jailbreak**.

## ptmx kqueue candidate: static sink audit and MiPhone reachability negative — 2026-11-13

The ptmx candidate received a focused A/B sink audit and a bounded MiPhone
replay. The source-backed lifetime shape is concrete: the A-shaped code stores a
raw `struct ptmx_ioctl *` in the knote hook, recovers `pti->pt_tty` from it in
the kqops callbacks, and frees the last-close ioctl after removing its minor
table entry. 24B119 instead carries a refcounted tty and re-resolves the ioctl
through the global id table under the interlock. This supports a stale-object
lifetime hypothesis; it does not by itself prove CVE identity or an exploit
primitive.

The binary comparison is:

| callback | 24A446 | 24B119 | delta |
|---|---:|---:|---|
| `ptmx_kqops_process` | `0xa7a38a0` / 48 insns | `0xa7e6f9c` / 92 insns | locked id-table lookup and live-count check |
| `ptmx_kqops_touch` | `0xa7a3ac8` / 52 insns | `0xa7e7278` / 96 insns | same lookup gate |
| `ptmx_kqops_event` | `0xa7a3b98` / 26 insns | `0xa7e73f8` / 102 insns | same lookup gate |

The common A/B path stores event fields into the `kevent_qos_s` output object
supplied by the kernel kevent machinery and updates ptmx/knote bookkeeping. The
audit found no attacker-controlled kernel destination/value pair. In
particular, the pointer-shaped stale hook is not equivalent to a validated
arbitrary write.

The device run was:

```text
PTMX_SECS=45 PTMX_THREADS=4 ./lab/run_ptmx_session.sh
ptmxrace 45 4 close
ptys ok=0 master_fail=616151 slave_fail=0 reg_fail=0
closes=0 scans=0 zero=0 err=0
survived=yes
HIT112474: no — no panic in the ptmx cluster from this session
```

All `/dev/ptmx` opens failed with `EPERM`; consequently the race created no
pty, kqueue, scan, or close. A prior 60-second receipt recorded the same
`ok=0`, `scans=0`, `closes=0` result, and an out-of-band `cat /dev/ptmx` also
returned `Operation not permitted`. This is a sandbox reachability-negative,
not evidence that the underlying bug is absent. SSH stayed up and the helper
remained uid/euid/gid 501.

The independent exact-build gate still rejects the claimed backend:

```text
backend 127.0.0.1:5350 offsets=kc_offsets.py
  [PASS] self_info — pid=886 uid=501
  [FAIL] kernproc — peer reports no kernel primitive
  verdict: NO_BACKEND
validator_rc=3
```

`lab/test_krw_validate.py` passed **19 tests** and `test_scanner_tooling.py`
passed **153 tests**. The ptmx candidate remains the strongest app-facing
84495/112474 inference, but exact attribution and app reachability remain
unresolved for this sandbox. The standing verdict is unchanged:

```text
target proof: CLOSED
kread backend: NONE
kwrite backend: NONE
```

No validated kernel read/write, controlled sentinel change, credential
mutation, uid 0, or jailbreak was obtained.

Receipts: `../../sptm-resources/results/run_ptmx_20261113_053545.log`,
`../../sptm-resources/results/run_ptmx_summary_20261113_053545.md`, and
`../results/krw_probe_2026-11-11a/ptmxrace_60s.log`.
