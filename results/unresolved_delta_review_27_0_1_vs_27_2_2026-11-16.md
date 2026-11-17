# Unresolved-delta review: iOS 27.0.1 (24A446) → 27.2 (24B119/24B5099f)

**Scope.** Static review of the existing 27.0.1↔27.2 comparison corpus in this
repo, excluding every previously disproven candidate. Two new re-pins were
executed this pass (§B1, §B2); everything else is a classification of prior
evidence. **No device run, no destructive diagnostic, no exploit procedure.**

**Builds.** A = 24A446 (27.0.1, the device build), B = 24B119 (27.2 KC) /
24B5099f (27.2 DSC/DT bundle). 24B156 is a metadata-only refresh of 24B119
(byte-identical `__TEXT_EXEC` across all 256 fileset entries —
`24B156_small_delta_kernel_audit_2026-11-09.md`), so the A446→B119 delta *is*
the whole security delta.

**Evidence grades.** **[O]** observed in this repo's binaries/device receipts;
**[I]** inferred (attribution, mapping, transfer); **[E]** external
(duper-cves / public notes) only. **KRW is never claimed without direct
evidence; standing remains `kread backend: NONE`, `kwrite backend: NONE`,
`target proof: CLOSED`.**

---

## A. Fix-revealed bugs — the 27.2 diff exposes what 24A446 contains

These are **not** "unpatched in 27.2"; they are bugs the 27.2 fix pins on the
A side. Confirmed vs hypothesis is stated per row.

| # | Component | Bug class | Evidence | Status |
|---|---|---|---|---|
| A1 | `AppleFSCompressionTypeZlib`/decmpfs (CVE-2026-113910) | Uninitialized/residual-heap **disclosure** on a normal file read (read-only) | **[O]** reproduced leak (chain S2b); B adds produced-vs-expected check | **Confirmed bug, read-side.** Worked from app; 0 stable offsets / no KASLR oracle in 50-run shaping; no write path. Not KRW. |
| A2 | `IOSurface` sel 17 (CVE-2026-112477) | Stale-client notification-node **lifecycle/UAF race** | **[O]** pre-fix condition reachable; B gate = `NotReady` flag `client+0xf1` + kalloc_type ordering | **Confirmed reachable condition.** Outcome is null-lock/DoS-shaped [I]; write lead **CLOSED** (typed-zone reclaim blocker). Not KRW. |
| A3 | `com.apple.kernel` ipc_entry/ipc_port request table (CVE-2026-112507, ipc_port fork) | Discarded-bound **OOB read + write + RMW** on `ie_request` index | **[O]** instruction-level: A read `0xa214fe4`, write `0xa215050`/`0xa21475c`, RMW `0xa214eac`; B adds `b.hi`→`brk #0xbffc` | **Confirmed code bug; LATENT.** Every `ie_request` producer is space+port-locked in-range; the one unlocked writer (`ipc_entry_grow_table` rescan) converges via `ipc_entry_modified` [O]. Device: `ipcfuzz` 11439/11439 kr=0, `ipclong` 40k×6 — never fired. Even if fired: constrained primitives (PAC pointer / 8×zero / OR-1), needs leak+groom. Not pinnable from uid 501; **not KRW**. |
| A4 | `tty_ptmx` kqops (CVE-2026-84495 + 112474, re-homing [I]) | Lifetime/refcount race on kernel object, **app-facing** (`open("/dev/ptmx")` + kqueue) | **[O]** B adds bounds-checked global id→object lookup (5 sibling sites, `lck_mtx` global, pointer table); **[I]** attribution from advisory wording ("app may write kernel memory") | **Fix-revealed delta; exact A-side UAF is hypothesis.** No XNU 13432 source; no device reproduction. Not KRW. |
| A5 | `fill_procworkqueue` / `workq_exit` (same advisory block) | Unsynchronized workqueue pointer/ref (**app-facing** via `proc_pidinfo(PROC_PIDWORKQUEUEINFO)`) | **[O]** B takes proc `lck_ticket`, retains workqueue with saturated-refcount guard (`ldadd`+`-0xfffffff`, `ldadda #0x1000000` saturation) | **Fix-revealed delta; new candidate in the 84495/112474 app-facing set.** Next-step device oracle named in-repo (`wdqrace`); not run. Not KRW. |
| A6 | IGMP/MLD deferred release (CVE-2026-112514, re-homing [I]) | Refcount/lifetime restructure, **network/membership-facing**; drain = interface-detach (privileged) | **[O]** `in_multi` +0x51/+0x74, `in6_multi` +0x61/+0x84 fields; overflow-checked relq counters; ~15 input-path functions gain `ldadd` release | **Fix-revealed delta; attribution [I].** Reclaim is kalloc_type typed-zone gated (same blocker as A2) [O]; prior 4.7M-op negative stands. Not KRW. |
| A7 | `rtm_scrub` (`route.c`) | **OOB** via `sockaddr_dl` `nlen+alen`-derived pointer | **[O]** B replaces one `cmp/b.ne` with four wrap/OOB guards; **[I]** A-side class from guard shape | **Fix-revealed.** Reachability: PF_ROUTE (3 sites, all in `rt_msg2`) → entitled/root, **not default-app**. Not KRW. |
| A8 | `pf_normalize_tcpopt` (`pf_norm.c`) | Option-length **OOB walk/read** | **[O]** B adds `cmp w12,#4; b.lo` before consuming an option-length pointer | **Fix-revealed.** Reachability: pf-scrub gated. Not KRW. |

## B. Sibling/residual claims — what 27.2 did *not* close

| # | Component | Bug class | Evidence | Status |
|---|---|---|---|---|
| **B1** | `com.apple.iokit.IOHIDFamily` caps-table lookups (CVE-2026-112515 siblings) | **OOB read** (4-byte u32 at `array + idx*0x14 + 8`, count-unchecked index) | **[O] — re-pinned this pass** (`iohid_caps_siblings_272_repinned_2026-11-16.md`): exactly **6** lookup sites; **A: 6/6 unguarded** (32-bit mul-wrap csel only); **B: 2/6 fixed** (the 112515 twins) + **4/6 still wrap-only** in 24B119. All six are `"hid "`-magic descriptor readers; all are **loads** (no store); one sibling (`fn 0x9a43fe8`) is **chained** — its caps index comes from another unguarded ×0x28-stride read. Cluster funnels through `0x9a96b00` (PAC vtable-slot dispatch, no static cross-kext reference found). | **The duper-cves 4/6 sibling claim is confirmed on our builds ([E]→[O]).** Reachability: descriptor producers are entitlement-gated [O §149.3] (`HIDDeviceAccessEntitlement`; `com.apple.developer.hid.virtual.device`); open question = whether any non-gated producer of the descriptor object exists. Index is kernel data, not a user scalar. **Read-only; no KRW; not demonstrated uid-501-reachable.** |
| **B2** | SPTM GMMU-TLBI verification (`verify-gmmu-tlbis-at-sync`) | Hardening coverage gap (the SPTM/DART-retype TLBI race surface) | **[O] — re-pinned this pass** (`sptm_tlbi_knob_dt_inventory_2026-11-16.md`): SPTM 27.2 adds the verification gated on three DeviceTree properties; the **shipped 24B119 d49ap DeviceTree sets none of them** (full lzfse-decoded DT parse, controls validated). | **Fix shipped but dormant in stock config on iPhone14,6** — the race surface is unchanged where the knob is unset. The A-side race was never demonstrated on-device (§4B stale-read negative, 0 structured PTE hits), and SPTM exploitation requires kernel R/W first. **Not a bug claim; not KRW.** |
| **B3** | ImageIO `_APPx::writeToStream` | Userspace OOB **read** during JPEG write | **[O] — confirmed 2026-11-17** (`b3_b4_dsc_diff_2026-11-17.md`): DSC extracted via `ipsw 3.1.739`; `nm` on 30542-symbol ImageIO dylib; `_APPx::writeToStream` A=`0x187b2a488` B=`0x187a9bfe0` changed **85/128 bytes** (18→41 insns). A uses `ldr w2,[x0+0x3c]` directly as CFWriteStreamWrite size with no bound check; B inserts `cmp x12,x11; csel x2,x12,x11,lt` to clamp to `min(remaining,declared)`. All other 23 changed writeToStream functions are address-relocation-only. | **Confirmed [O].** OOB read leaks heap content into the JPEG bytestream. Surface: any process writing a JPEG via ImageIO with a crafted APPx whose declared-size > buffer-remaining. Userspace only; no kernel boundary. Not KRW. |
| **B4** | libarchive RockRidge | Userspace **DoS** (infinite loop; upstream fixed, Apple did not take) | **[O] — confirmed 2026-11-17** (`b3_b4_dsc_diff_2026-11-17.md`): `_parse_rockridge` 150 insns both builds, **0 logic bytes differ**; `_parse_rockridge_SL1` 100 insns both, **5 bytes differ — all address relocations** (adrp page and branch-target offsets from DSC repositioning). Logic is bit-for-bit identical. | **Confirmed [O]: Apple did not patch libarchive RockRidge in 27.2.** Bug is present on 24A446 and unchanged in 24B119. Userspace DoS (infinite/excessive loop on crafted ISO-9660 RockRidge image). Not KRW. |
| B5 | AppleAVE2 private producer (CVE-2026-112468/112469/112470/112689/112705) | Intra-object overwrite candidate / validator bypass | **[O]** A already reads and rejects `pInfo+0x420 >= 0x15` at `0x842bd2c`; candidate offsets are validation/logging **reads**; no candidate-field store found; **[I]** producer mapping `x19+0x318`↔kext `pInfo` and public-HEVC→private-field mapping **unproven** | **Hypothesis.** `AVE_PSInfo_Make` remains an intra-overwrite candidate, not controlled kernel corruption. Not KRW. |
| B6 | NECP resolver TLV (CVE-2026-112507, NECP fork) | TLV parser OOB (read/write unestablished) | **[I]** 27.2 parser rewrite + "Invalid TLV length" string; device `necpfuzz` ran negative-in-window | **Hypothesis, fork unresolved.** The ipc_port fork (A3) is the confirmed write-shaped localization; the NECP branch may carry a separate bundled bug. Not KRW. |

## C. Review debt — stripped-binary mass, **not** claims

| # | Component | Class | Evidence | Status |
|---|---|---|---|---|
| C1 | CVE-2026-112576 COW/memory-integrity cluster | VM COW/copy-on-read | 10 stripped iOS VM rows inseparable per-function from other VM CVEs | Unresolved hypothesis; not assigned to 84495; not an app-controlled primitive. |
| C2 | CVE-2026-112610 CoreGraphics used-CMap | Userspace OOB (CMap vehicle) | Patched dimension/clamp path plausible; embedded-CMap vehicle did not reach residual `_csr_create` loops | Static userspace lead; no device crash, no kernel boundary crossing. |
| C3 | CVE-2026-113950 font parser | Userspace parser OOB | Strong new `Push`/`Pop` bounds-check cluster in the A15 parser lib; pre-fix condition unproven | Parser hypothesis only; no kernel primitive. |
| C4 | CVE-2026-112665 kernel-layout disclosure | Info disclosure | No localized function, caller, or user-visible disclosure; the IOHID caps pair must **not** be relabeled as 112665 | Unresolved advisory mapping — not evidence of kread. |
| C5 | Residual core-kernel rows (112606, 65350, 112679, 112517, 112516, 112698, 112501, 112624) + 426-row reconciliation mass | Unknown (no symbol + no source evidence on 196 rows) | 24A446 kernel stripped (`nsyms=0`); final reconciliation: unresolved=182, escalated=87, deprioritized=124, eliminated=31, plausible=2 | Review candidates, not exploit claims. |

## D. Excluded (previously disproven — not re-opened)

- **112459 IMF/DCP race** — client code identical A→B [O]; fix elsewhere; `imf` sel15 permanently `0xe00002bc` (debug-gated) [O].
- **112696 / 84494 ANE** — H11 kext closed via `uc_flow_audit`; uid-501 sandbox cannot create the required state [O].
- **112474-as-IGMP/MLD vehicle** — superseded: re-homed to tty_ptmx [I]; IGMP/MLD → 112514.
- **112515-as-general-KRW** — the caps-table delta is a **read** bound only; the "KRW" reading was a mislabel.
- **2025-24257 IOGPU bitmap**, **AppleFirmwareKit sel1** — unreachable on this device [O].
- **WS-A `ldrsw [x19+0xb8]`×64** — structurally identical in B119; bounded internal enum, CLOSED negative [O].
- **IOSurface 112477 as write lead; decmpfs as write; JPEGDriver; AppleDiskImages2; ApplePPMUserClient; openable-IOKit census surface** — all closed negatives [O §168–§170, §376, campaign 2026-11-16].

## E. What this review does *not* establish

Nothing here demonstrates: a stable KASLR leak, an attacker-chosen kernel
destination+value, kernel R/W, a ucred patch, uid 0, or a jailbreak — on
either build. Every "unresolved" row is a *review* disposition; the two
items upgraded this pass (B1, B2) are observations about code shape and
shipping configuration, not exploitability claims. Device diagnostics for
this review: none (host-only, read-only).

## F. Recommended next work (static-first, non-destructive)

1. **B3/B4 DSC spot-check**: extract the 24B119 (or 24B5099f) dyld_shared_cache
   from the IPSWs already in sptm-resources; diff `ImageIO` `_APPx*` /
   `writeToStream` and the libarchive RockRidge parser against 24A446.
2. **A5 device oracle** (`wdqrace`): bounded `proc_pidinfo`-driven race probe —
   non-destructive, no panic-pressure pattern.
3. **A4/A5 naming**: obtain the matching XNU 13432.42.x source or KDK DWARF for
   `tty_ptmx` kqops and `fill_procworkqueue` to convert the [I] advisory
   attribution into source-confirmed bug class.
4. **B1 producer question**: enumerate every constructor path that builds an
   `"hid "`-magic descriptor object in IOHIDFamily and check each for an
   entitlement gate — the one test that decides whether the 4 open siblings
   are latent or reachable.
