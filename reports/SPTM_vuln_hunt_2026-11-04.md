# SPTM vulnerability hunt — offline triage (24A446 / SPTM-820.0.22)

**Scope:** find *additional* SPTM-side defects beyond the documented retype TOCTOU,
using only hash-pinned `sptm_27.0.1.bin` vs `sptm_27.2.bin`, existing Ghidra
notes, and DeviceTree/kc cross-refs. Labels: **[O]** observed in binaries/docs,
**[I]** inferred hunt hypothesis, **[D]** not yet exercised.

**Headline [O]:** the 27.2 SPTM delta adds exactly **two** new named violations
(`VIOLATION_T8110_DART_UNGANG_GAPF_RACE`, `VIOLATION_NVME_ILLEGAL_HIBERNATION_QUEUE_LATCH`)
and ~16 KiB of `__TEXT_EXEC` hardening around **retype + UAT sync + GAPF bootstrap**.
TXM images show **no new `VIOLATION_*` tokens** in the string diff — SPTM is the
security-relevant mover for this train.

---

## Tier 0 — already established (not “new”, but the anchor)

| ID | Mechanism | 27.2 fix legs | Campaign |
|----|-----------|---------------|----------|
| **SPTM-RETYPE-TOCTOU** | Retype publishes protected type while DART/GMMU mapping may remain live | `iommu_read_refcnt` gate, TLBI verify, Dekker lock | `BYPASS_DESIGN.md`, `sptm_core.py`, `race` |

On 24A446 **[O]**: no `iommu_read_refcnt`, no TLBI verify register path, no Dekker
strings; `issue-gmmu-tlbis-at-retype` **absent from boot DT** → variant **W**
(wide window) per `WRITEUP_SPTM_27.2_patch_analysis.md` §7a.

---

## Tier 1 — highest-priority *new* hunts (patch delta points here)

These are the only SPTM violations **added in 27.2**; Apple implicitly marks them
as previously reachable failure modes.

### 1. UNGANG / GAPF race (sibling of retype TOCTOU)

**[O]** New violation `VIOLATION_T8110_DART_UNGANG_GAPF_RACE`; handler table slot
at T8110 descriptor `+0x190` (`WRITEUP` §6b, §7c). Old image had **no** slot — race
was not a first-class abort.

**[O]** DT on 24A446: `dart-ungang-shared-ps` present; `allow-pte-remap` present;
no `relaxed-rw-protections` in either build (`reports/DT_knob_state_24A446_vs_24B5099f.md`).

**[I] Hypothesis:** a race between **ungang shared page-table state** and **GAPF
instance** updates (clock-protection slices, `FUN_0270cc310` bootstrap path) may
allow transient inconsistent GAPF/DART view **without** going through the main
`sptm_retype` narrative — or may **widen** the same stale-mapping window when
combined with remap-capable DART config.

**Offline next steps:**
- Decompile **old** `t8110dart.c` paths that touch `dart-ungang-shared-ps` and GAPF
  register writes; diff against 27.2 `FUN_0270cc310` + new RACE abort site.
- Map numeric violation index **9** (`UNGANG_GAPF_RACE`) to the basic block that
  fires (table at `0x02701f208`, new entry at `+0x190`).
- Device **[D]:** tripwire scan for `VIOLATION_T8110_DART_UNGANG_GAPF_RACE` during
  AGX/JPEG/AVD campaigns (`sptm_core.py --scan-logs` pattern already includes
  `VIOLATION_T8110_DART_*`).

### 2. Hibernate / NVMe queue latch

**[O]** New `VIOLATION_NVME_ILLEGAL_HIBERNATION_QUEUE_LATCH`, `enforce_no_hib_latch`,
`hib_header_copy->handoffPageCount < HIB_HANDOFF_PAGECOUNT_LIMIT`, SK hibernation
hook panics (`sptm_hibentry.c`, `hibernate_restore.c` paths in string diff).

**[I] Hypothesis:** pre-27.2, hibernation handoff may **under-validate** queue latch
state or **handoff page count** → memory safety or state confusion in SPTM hib path
(not app-DMA reachable under normal JB threat model, but **boot/hib** and **SK** edge).

**Priority:** lower for app-driven JB; keep for completeness and for “panic → info
leak” research.

---

## Tier 2 — pre-existing RACE tokens on 24A446 (unchanged names, unexploited in lab)

All of these exist in **both** builds — 27.2 did **not** add a new violation name
for them. They are **parallel race classes** in the same monitor, not proven duplicates
of the retype bug.

| Violation | Source hints (strings) | Reachability sketch | Hunt angle **[I]** |
|-----------|------------------------|---------------------|-------------------|
| `VIOLATION_T8110_DART_PS_WR_DIS_RACE` | `t8110dart.c` | DART power-state vs write-disable | DMA during PS transition; try **dart-usb** / **dart-ane** power hooks |
| `VIOLATION_T8110_DART_RACE` | generic DART | Any DART op | Fuzz IODARTClient selector `0x136` + concurrent map/unmap/retype from kernel **[D]** |
| `VIOLATION_T8110_DART_SID_RACE` | SID table updates | Multi-SID mappers | Concurrent JPEG+AVD if shared DART instance **[D]** |
| `VIOLATION_SART_CPU_RACE` | SART IOMMU | CPU vs SART map | Secondary IOMMU on A15 — kernel-triggered, not app **[I]** |
| `VIOLATION_CPUTRACE_VA_RACE` | `cputrace.c`, type **37** `XNU_CPUTRACE_VA_BUFFER` | Same vtable row as retype gate types | **Retype gate shared with types 11/17/35/37** — VA buffer lifetime vs retype **[I]** |
| `VIOLATION_POSSIBLE_PENDING_TLBI` | core pmap | CPU TLBI ordering | Adjacent to retype; check if old path can retype with pending TLBI |
| `VIOLATION_POSSIBLE_PENDING_CACHE_FLUSH` | cache ops | PT updates | Pair with UAT flush `0270abc74` ordering |

**Standout for this lab:** **`CPUTRACE_VA_RACE` + type 37** — shares the **same
per-type descriptor slot +0x70** retype gate family as `XNU_DEFAULT` (11) and
`XNU_USER_TPRO` (17). Offline: trace `cputrace_va_*` vs `sptm_retype` ordering on
**old** image only.

---

## Tier 3 — config / policy bugs (no new violation, but 27.2 added explicit guards)

| Knob / guard | 24A446 **[O]** | 27.2 change | Hunt **[I]** |
|--------------|----------------|-------------|--------------|
| `allow-pte-remap` | present | + panic if combined with `relaxed_rw_protections` | Enable remap on a **test DT** (if ever modifiable) — old may allow unsafe combo |
| `relaxed-rw-protections` | absent in DT | guard added | If SecureDT differs from boot DT **[unresolved]**, old might still parse combo |
| `verify-gmmu-tlbis-at-sync` | absent | only **sgx** enabled on 27.2 DT | On **27.2**, non-sgx DARTs = old behavior (`BYPASS_DESIGN` §2.2) — negative control on patched OS |
| `issue-gmmu-tlbis-at-retype` | absent boot DT | UAT init defaults **off** **[O]** | Variant W — already in campaign |

---

## Tier 4 — large SPTM surfaces not yet RE’d for bugs

| Area | Violation cluster | Why look |
|------|-------------------|----------|
| Subpage user root tables | `VIOLATION_ILLEGAL_SUBPAGE_*` (8+ kinds) | Complex alloc/free; refcount bugs **[I]** |
| IO filter | `VIOLATION_OUT_OF_BOUNDS_IOFILTER`, write size / alignment | Multi-page IO **[I]** |
| Dispatch / sysctl | `VIOLATION_ILLEGAL_SPTM_SYSCTL_*`, `ILLEGAL_DISPATCH_*` | Kernel→SPTM selector fuzz **[D]** — selectors not pinned **[O]** |
| Tag / PAPT | `VIOLATION_DANGLING_PAPT_TAG`, illegal tag frames | Integrity bypass adjacent to retype **[I]** |
| Guest / internal VM | `sptm_allow_vm_isa_internal_guests` (27.2 only) | New attack surface on 27.2+, not 24A446 |

**TXM:** `txm_27.0.1.bin` vs `txm_27.2.bin` — no new violation strings in diff;
still worth a **size/`__TEXT_EXEC` diff** for dispatch-table hardening separate from
SPTM **[D]**.

---

## Tier 5 — kernel / advisory stack (not SPTM binary, but composes with SPTM goal)

From `reports/IOS27.2_advisory_crossref.md` — fixes on **24A446** that touch the
same DART clients as `BYPASS_DESIGN` §3.1:

- **CVE-2026-112477** (IOSurface race) — backing store for avd/jpeg/AGX paths.
- **CVE-2026-112696 / 84494** (ANE kernel write) — `dart-ane`.
- **CVE-2026-112459** (IOMobileFramebuffer race) — `dart-dcp`.
- **CVE-2026-112479** (USB OOB read) — different threat model (malicious USB).

These are **not** SPTM defects but may provide **kernel R/W** that SPTM chain lacks
(S5). IOSurface item is the closest thematic neighbor to stale mappings.

---

## Recommended offline work order

1. **UNGANG/GAPF** — old-only code paths + table index 9 handler (Tier 1).
2. **CPUTRACE_VA_RACE** vs type-37 retype gate (Tier 2, shared vtable with known types).
3. **PS_WR_DIS_RACE** — power-state transition vs concurrent DMA on one reachable DART.
4. **Subpage root table** — static audit for missing refcount checks (Tier 4).
5. **TXM** — structural diff if SPTM hunts stall (Tier 4).

---

## What this hunt explicitly deprioritizes

- Re-deriving the **main retype TOCTOU** (documented).
- Claiming **CVE ↔ SPTM** mapping (advisory crossref: **uncredited** **[I]**).
- **Synthetic sim hit rates** as hardware truth (`lab/sptm_toctou_sim.py` is model-only).

---

## Reproduce string / violation inventory

```sh
rg '^VIOLATION_.*RACE' sptm_old_strings.txt sptm_new_strings.txt
comm -13 <(sort sptm_old_strings.txt) <(sort sptm_new_strings.txt) | rg VIOLATION
python3 lab/macho_metadata.py sptm_27.0.1.bin sptm_27.2.bin  # segment growth
```

Evidence core: `FINDINGS_27.0.1_to_27.2.md`, `WRITEUP_SPTM_27.2_patch_analysis.md`,
`ROOT_CAUSE_how_the_bypass_worked.md`.
