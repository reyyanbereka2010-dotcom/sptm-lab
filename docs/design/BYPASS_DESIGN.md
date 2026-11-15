# SPTM bypass design — stale DART/GMMU mapping across page retype (SPTM-820.0.22)

**Status:** design document. It converts the lab's root-cause analysis
(`docs/analysis/ROOT_CAUSE_how_the_bypass_worked.md`, `docs/analysis/WRITEUP_SPTM_27.2_patch_analysis.md`,
`docs/analysis/FINDINGS_27.0.1_to_27.2.md`, `reports/`) into a staged campaign for
demonstrating the window on **iPhone14,6 (D49AP, t8110, iOS 27.0.1 / 24A446,
SPTM-820.0.22)**. It contains no device-executable code, implements neither
supporting primitive end-to-end, and claims no measured result. Labels:
**[O]** observed · **[I]** inferred · **[D]** design (not yet exercised).

**Threat model:** a userspace principal that (a) drives a DMA-capable device
through a documented client stack and (b) influences allocator/page lifetime.
No kernel privileges, no physical-address primitive assumed up front.

**Goal:** land a device DMA transaction on a physical page *after* SPTM has
retyped it to a protected type, through a mapping the device still considers
valid. Read first; write is escalation (§4E).

## 0. Alignment with the public four-stage jailbreak chain

The campaign is expressed in this document's own terms (§4 A–E, driver stages
B–E in `sptm_jb.py`); for reviewers, here is the mapping onto the standard
public chain (entry → sandbox escape → kernel → remount/AMFI), with honest
status. Nothing in this table claims a 0-click or shipping-user exploit.

| Public stage | This lab's equivalent | Status |
|---|---|---|
| 1. Web/app exploit — initial arbitrary code execution in a component or sideloaded app | The operator-sideloaded `JBApp` (dev-provisioned) is the deliberate foothold: stage-1 code-exec-in-app exists **by construction**, not by a WebKit or 0-click bug [O]. A WebKit/remote entry point is out of scope and not designed here [D]. | foothold [O]; real entry exploit [D] |
| 2. Sandbox escape — code sees outside its container | §3.1 DART client-stack reachability + §4A–C fire path. Device-side ground truth collected 2026-10-26 [O]: from the app container, `posix_spawn("/bin/sh")` → EPERM and process enumeration (`sysctl(KERN_PROC_ALL)`, libproc `proc_listallpids`) → EPERM (surfaced honestly by the in-app SSH builtin shell). IOKit user-client reachability now proven **live** [O]: `AppleJPEGDriver`/`IOMobileFramebuffer` open at every type 0–7, `AGXAccelerator` at type 1 (§3.1 sweep). No escape is exercised; the DART/DMA route in §3–§4 **is** the designed escape. | reachability [O]; escape [D] |
| 3. Kernel exploit — highest-privilege read/write | §4C race trigger → §4D read primitive (canary / structured-PTE verdicts) → §4E write escalation. Wiring-checked stubs in `sptm_core.py` [O-code]; **first authorized on-device campaign ran 2026-10-26** (in-app `race`, §6): real VideoToolbox `RequireHardware` fire through dart-avd, `hardware_measurement: true`, 36 trials, 0 hits — the §4B/§4E stale-mapping condition is not yet formed (pool buffer alive across the groom), so a hit is not possible yet [O]. The uid-0 milestone (`KernelElevator` patching `cr_uid`/`cr_ruid`/`cr_svuid`, offsets in `offsets_27.0.1.json`) sits behind §4D+§4E. | fire path [O]; race formation, read, write [D] |
| 4. Remount rootfs read-write + AMFI patch | `sptm_jb.py` stage D (neutralise the SPTM re-enable path = the persistence/AMFI-equivalent patch point) and stage E (bootstrap/tweak injection). All answers-honest-until-§4E per the driver header [D]. | [D] |

Corollary [I]: every stage above 1 is blocked on stage 3's read primitive
(§4D) — matching the repo's "two missing primitives" framing (§5). The only
device-derived facts in this chain so far are stage-1-by-construction and the
stage-2 sandbox-denial observations above [O].

## 1. The defect being weaponized (one paragraph)

In SPTM-820.0.22 the retype path publishes a page's new (protected) type based
on CPU-side reference state only: the eligibility gate (`0270dc7b0`) decides on
`read_refcnt` (`fte+8`) and flags, with **no** IOMMU read-refcount term [O];
the GMMU TLBI it issues is followed by a status-token poll (`0x102`/`0x103`)
but **no hardware completion check** [O]; the UAT critical section is guarded
by a single one-holder flag, not a real lock [O]. 27.2 closes all three legs
(`iommu_read_refcnt` gate `0270dd084`, verification-register check in
`0270e96f8`/`0270ad8f0`, Dekker gate+lock `0270b0eb8`) [O]. The window is the
gap between "new type published" and "stale device translation actually
retired."

## 2. Two structural insights that shape the campaign

### 2.1 The 27.0.1 drain may not run on this device at all (knob-state fork)

- The retype-time drain is **conditional**: old `sptm_retype` (`0270e8d9c`)
  issues the GMMU TLBI + poll "for CPU pages with the
  `issue-gmmu-tlbis-at-retype` device-tree knob set" (stored at
  `uat->flag_0x80` by old UAT init `0270af4d4`) [O — WRITEUP §3.2].
- The 24A446 **boot DeviceTree does not contain** `issue-gmmu-tlbis-at-retype`
  [O — WRITEUP §7f].
- 27.2's DeviceTree **explicitly sets** the (new) verification knob to 1 on
  `/arm-io/sgx` [O — report §11]. A deliberate flip suggests the silent
  default is *off* [I].

**Consequence [I]:** on 24A446 the retype path may publish the protected type
with **no GMMU TLBI at all**, leaving the stale device translation alive until
the DART's *next* flush on that UAT/context (an unmap, a sync, any other
invalidation). The "one-shot timing window" of ROOT_CAUSE then widens into a
**macroscopic window**: variant **W** below. If the knob is actually on (the
SecureDT delivered to SPTM at EL2 may differ from the boot DT — §7g), the
campaign runs the narrow variant **N**.

**Resolve before hardware [D]:** (1) extract the 24A446 DeviceTree from
`vuln-27.0.1.ipsw` (`compression_tool -decode -a lzfse`, then node walk — same
method as report §11) and enumerate per-dart-node properties; (2) decompile the
old `sptm_retype` else-branch (`flag_0x80` clear) to see exactly what a
GMMU-mapped CPU page's retype does with no drain.

### 2.2 The 27.2 fix is opt-in per DART — non-GPU DARTs may still be open

- The 27.2 gate and verification run **only when** the per-instance flag
  (`struct+0x81`) is set from `verify-gmmu-tlbis-at-sync`; without it the 27.2
  path "follows the same sequence as 27.0.1" [O — report O7].
- Only `/arm-io/sgx` is confirmed enabled in the 24B5099f DeviceTree [O —
  report §11]; the other 18 dart nodes were never enumerated for this property
  [O — absence of evidence].

**Consequence [I]:** the patch is only as wide as its device tree. If any
non-sgx DART node in the 24B5099f DT lacks the property, that DART on the
**patched** build retains 27.0.1 behavior — the same campaign applies to 27.2
via that DART. (Secondary: report O6/H3 — the enabled check is single-shot and
possibly global-bit — could leave a sliver even where enabled; lowest
priority.)

**Resolve [D]:** parse the full 24B5099f DeviceTree (`im_extracted/27_2` or
straight from `iPhone14,6_27.2_24B5099f_Restore.ipsw`) and list
`verify-gmmu-tlbis-at-sync` for **every** dart node.

## 3. Reachability map: which DART, which page

### 3.1 DART candidate table [D, built on O device data from WRITEUP §7b/§7f]

| DART (id) | Client stack (userspace) | Mapping control | DMA trigger | Verdict |
|---|---|---|---|---|
| `dart-usb` (0x04) | IOUSBHostFamily user clients | explicit buffer lifetime | transfer scheduling, µs-scale | **primary** |
| `dart-avd` (0x0d) | VideoToolbox decode sessions | IOSurface-backed | frame decode | secondary |
| `dart-ane` (0x0f) | ANE user client | program/activation buffers | inference dispatch | secondary |
| `dart-jpeg0/1`, `dart-ave` | ImageIO / encoder sessions | IOSurface-backed | decode/encode | secondary |
| `dart-dcp` (0x05) | IOMobileFramebuffer user clients | swap surfaces, vsync-locked | frame submit | tertiary |
| `dart-isp` (0x0b) | camera stack | session buffers | capture | situational |
| `dart-sio` (0x03) | low-power IO peripherals | indirect | indirect | weak |
| `sgx` (GPU, `iommu-mapper,gfx`) | Metal | finest timing (pre-queued encoders) | blit/compute | **27.2 negative control** (verified path there) |
| `dart-sep`, `dart-aop`, `dart-pmp` | coprocessor-owned | — | — | excluded |
| `dart-apcie0/1` | no accessible device on iPhone | — | — | excluded |

Notes: `AppleT8110DART` advertises `IOUserClientClass: IODARTClient` [O] — a
*direct* DART user client exists; its selector surface has since been
**audited [O]** and is introspection-only (see
reports/dart_userclient_audit_24A446.md: `IODARTClient` exposes exactly one
selector, 0x136, a read-only instance-state dump; `IODARTMapperClient`
exposes 9 introspection selectors incl. GetAllocations (0x0b) and
retrieveVMLimits (0x10); **no userspace map/unmap exists**). The "trivial
4A" hypothesis is therefore closed: the fire path must ride a real DMA
driver stack, with dart-usb (primary) as above. The audit's one open item
is the unnamed shared entry gate called at the top of both externalMethods;
client reachability from an arbitrary app is unproven until it is named.
GPU mappings additionally pass AGX's own page-table/TLB layers above DART [I],
so GPU is kept as the control, not the primary.

**Container-reachability probe, 2026-10-26 [O — on-device, read-only]:** from
inside the operator's app container (uid 501, 24A446), `IOServiceOpen(type 0)`
**succeeds** on `AppleJPEGDriver` (dart-jpeg0/1 stack) and
`IOMobileFramebuffer` (dart-dcp stack) — both handles opened and closed
cleanly. `AppleAVD` → `kIOReturnNotPrivileged` (0xE00002C1, entitlement-gated);
`AGXAccelerator` and `AppleUSBHostController` → `kIOReturnUnsupported`
(0xE00002C7 — type 0 is not their client type; reachability per-client-type
still open); `AppleT8110DART` matches but type 0 → `kIOReturnBadArgument`
(0xE00002C2, consistent with the introspection-only audit above). The §3.1
open item "client reachability from an arbitrary app is unproven until it is
named" is therefore answered for jpeg0/1 and dcp **live** [O]; the primary
dart-usb stack needs its real user-client type probed next [D]. Raw evidence:
`results/probe_reachability_2026-10-26.txt`.

**Open-type sweep, same day [O — on-device, read-only]:** `IOServiceOpen`
types 0–7 swept per service (`probe -types`, in-app shell; return codes now
decoded in the tool: signed → two's-complement + IOKit name). Results:
`AppleJPEGDriver` and `IOMobileFramebuffer` open cleanly at **every** type
0–7; **`AGXAccelerator` opens at type 1** — its real client type, so the
GPU/sgx stack (§7's 27.2 negative control) is user-client-reachable from the
container [O]; `AppleUSBHostController` and the `AppleUSB20XHCI*` port nodes
(same svc 0x720b) reject **all** of types 0–7 with `kIOReturnUnsupported` —
dart-usb's direct user-client type is >7 or rides a different entry point,
still unnamed [D]; `AppleAVD` → `kIOReturnNotPrivileged` at **all** types
(entitlement gate, not a type problem). Net: three DMA-capable stacks
(jpeg0/1, dcp, sgx-t1) are openable from an arbitrary app with zero
entitlements; dart-usb remains unproven [D]. Raw evidence:
`results/probe_typesweep_2026-10-26.txt`.

### 3.2 DAPF/GAPF geometry bounds any hit

A stale TLB hit only completes if the accessed physical address also passes
that DART's DAPF protection filter [I]. `dart-pmp` exposes 15 enabled slices
covering `0x20001c000–0x211eedf07`, largest ≈12.4 MB at
`0x2002c4000–0x200f1c000` [O]. A page retyped to a protected type *outside*
the target DART's slices fails silently — indistinguishable from a drained
mapping unless faults are surfaced separately [D]. **[D]** Enumerate the DAPF
blobs for all 8 responding DARTs (the pmp blob was already read via IORegistry)
and overlay with where the §3.3 consumers allocate; pick the DART whose slices
overlap the groom target.

### 3.3 Which page types are the targets

The retype gate serves types **11, 17, 35, 37** (vtable slot `+0x70`, table
base `0x92200`, stride `0x90`) [O], and the in-binary assert "Only CPU pages
may need a GMMU TLBI on retype" marks them CPU-visible page types [O]. Their
identities (kernel page-table pages? protected kernel data? TXM-adjacent?) are
**unpinned** [I]. **[D]** Pin them by decompiling each type's full descriptor
vtable and by finding the XNU-side callers of the retype selector in the
24A446 kernelcache — that names the exact protected consumer to groom for.

## 4. The chain, stage by stage [D throughout]

### A. Mapping acquisition
Via the chosen §3.1 stack: allocate page-aligned buffer **B** (contents =
per-trial canary, §4D), bind it to the device so DART **D** holds translation
**M: deviceVA → PA(B)**, and quiesce device traffic. M must *outlive* B's
CPU-side references.

### B. Stale-mapping condition
Free B CPU-side while the driver-side unmap/flush is deferred or racing.
Immediately groom so PA(B) is recycled into a protected consumer. Preferred
groom: **page-table churn** — rapid `mmap`/`madvise(MADV_FREE)`/`munmap`
storms make XNU allocate fresh L2/L3 PT pages constantly [I], which are
exactly the kind of page SPTM retypes (types 11/17/35/37 candidates, §3.3).
No kernel primitive needed.

### C. Window exploitation — two variants
- **Variant W (knob off, §2.1):** no retype-time drain exists; the stale
  translation survives until DART D's next flush on that context. Keep the
  DART otherwise idle (no competing unmaps on that SID) and fire any time
  before the next flush. Window: macroscopic.
- **Variant N (knob on):** fire immediately after the free/groom trigger
  returns; window ≈ publish→hardware-retire. Sweep the fire delay δ to map it.

One-shot semantics: a single transaction per window; iterate.

### D. Readout and attribution (the canary becomes the detector)
Per trial: fill B with a unique canary tag before freeing. Fire one device
read of the stale deviceVA. Verdicts:
- **canary returned** → pre-retype read or drained-in-time (miss, benign);
- **non-canary, structured** → **HIT** — protected page read through the stale
  mapping. If the groom was PT-churn (§4B), the content is page-table entries:
  structurally recognizable (valid PTEs, PA<<14 | attrs), i.e. *self-validating*
  [I] — and the leak of PTEs is itself a kernel physical-layout disclosure,
  which **bootstraps the address-disclosure primitive the lab listed as
  missing** (ROOT_CAUSE "not established"): hit #1 teaches the physical map;
  later hits can be aimed [D].
- **fault / no completion** → mapping drained or DAPF-blocked; log separately.

### E. Escalation to write
DMA buffer mappings are typically RW [I]; the same window permits a device
*write* into the retyped page. With the PT-page groom, overwriting a PTE
yields an attacker-influenced physical mapping under a kernel page table —
the full SPTM integrity-bypass payoff [D]. Corrupting live PT pages panics;
validate the read path end-to-end first.

## 5. The two "missing primitives", concretized

| Lab's missing primitive | This design's answer |
|---|---|
| PA / DART-handle disclosure | bootstrapped: PT-page groom makes hit #1 leak PTEs (§4D) [D]; DAPF enumeration narrows ranges (§3.2) |
| controllable DMA client | §3.1 table: IOUSBHostFamily / VideoToolbox / ANE user clients; the un-audited `IODARTClient` surface is now audited [O] — introspection-only, no map/unmap (reports/dart_userclient_audit_24A446.md) |
| (supporting) timing trigger | CPU free + churn loop; precision required depends on §2.1 knob state |

## 6. Measurement protocol (making results hardware-derived)

- Trial loop parameters mirror the sim's schema (master seed, per-round seeds,
  δ sweep, verdict classes) so model-derived and hardware-derived JSONs are
  directly comparable. Extend `lab/sptm_toctou_sim.py` with an explicit
  protect→access delay parameter and the canary/PTE/fault verdict classes [D].
- Record per trial: timestamps, δ, verdict, content-class hash, DART id, SID.
- A hardware claim only passes the METHODOLOGY §5 checklist; the empirical
  hit-rate(δ) curve is the window-width estimate.
- Capture console/panic logs per trial: the FTE assert
  `iommu_read_refcnt … for FTE %p` (27.2) and the `VIOLATION_T8110_DART_*`
  family are the expected tripwires [O].
- **First hardware-derived campaign, 2026-10-26 [O — operator-authorized]:**
  the in-app `race` command runs this protocol live with the REAL §4C fire
  path — `AVEDmaClient` (VideoToolbox `RequireHardware` decode through
  dart-avd; preflight **passes** in the app container, no entitlements),
  falling back to the modeled app-mmap-churn client only if it didn't.
  12 iterations × 4 rounds × 3 δ = 36 trials completed as real device DMA
  transactions (`hardware_measurement: true`), wall 3.7 s, **hits=0 across
  all δ** — expected and honest: the §4B/§4E stale-mapping condition is NOT
  yet formed (the canary buffer is pool-owned and alive across the groom),
  so every verdict is `pte` in the content-classification sense of §4D,
  never a window observation. Raw evidence:
  `results/race_campaign_2026-10-26.txt`. Next increment: release the pool
  buffer CPU-side inside the §4B race so the stale-mapping condition can
  actually form [D].
- **Stale-formation sweep, 2026-10-26 [O — operator-authorized "full access"]:**
  four §4B formation modes ran live via `race [IT] [RD] [mode]`, plus a NEW
  owned-memory fire path — `MTLBlitClient` ("metal"): a GPU blit through AGX
  between two buffers we allocate (src IOSurface-backed via
  `newTextureWithDescriptor:iosurface:plane:` — requires `kIOSurfacePixelFormat`
  ('BGRA') on the surface or the first fire aborts [O]). Results, all honestly
  attributed: (1) **purgeable/volatile is a no-op on VT pool surfaces AND on
  our own IOSurface** — `IOSurfaceSetPurgeable` succeeds (kr=0) but contents
  stay intact ("src-post: intact") at 128 MB and 512 MB transient pressure;
  **foreground userspace cannot force reclaim** — the purgeable route to the
  §4B stale-mapping condition is closed [O]; (2) **poolflush is the one REAL
  CPU-side release** — `VTSessionCopyProperty(kVTDecompressionPropertyKey_
  PixelBufferPool)` + `CVPixelBufferPoolFlush(ExcessBuffers)` actually
  deallocates the pool's unused IOSurfaces while the session (dart-avd
  context) survives and decode keeps working — but decode #2 re-maps fresh
  pages, so the readback is fresh frame content (pte unstructured, no stale
  observation yet); (3) the Metal path runs 18/18 trials clean
  (`hardware_measurement: true`), canary survives intact (no reclaim → no
  window). Hits remain 0 in every mode; per-trial evidence:
  `results/race_formation_modes_2026-10-26.txt`. Bug found+fixed [O]: an
  unbounded Data-append loop on an EMPTY tag hung the SSH shell thread
  (90 s timeouts) — fixed via tag guard + probe-tag preflight. Next
  increments [D]: (a) reclaim via app backgrounding (system-level pressure),
  (b) poolflush + P-frame reference re-read (make the DEVICE re-read a
  freed-then-churned page through a possibly-stale dart-avd mapping),
  (c) AppleJPEGDriver IOKit submission path (open at all types 0–7 [O]).
- **P-frame reference-read probe ("pref" mode), 2026-10-26 [O — run 2]:**
  increment (b) executed and CLOSED. Design: the fire sample is a true
  P-frame (GOP pinned: `AllowFrameReordering=false`, `MaxKeyFrameInterval=
  600`; P-ness OBSERVED per session via the encoder's own
  `kCMSampleAttachmentKey_DependsOnOthers` attachment — trace shows
  `sample1: dependsOnOthers=1 notSync=1`), both encoded frames carry
  IDENTICAL pixels so motion compensation copies the reference nearly
  verbatim, and the canary'd I output is the reference candidate. A
  tag-presence scanner (`countTagOccurrences`, canary PRESENCE — distinct
  from §4D's exact full-buffer match) counts canary content in the fire
  output: canary visible = the device re-read our CPU-written pages
  through dart-avd; PT bytes instead = the stale-mapping observation.
  Three-way validated result: pref (36 fires) tag-hits **0**, classic
  control (36 fires, no flush, reference buffer alive and held) tag-hits
  **0**, purgeable scanner control (readback IS the canary buffer)
  tag-hits **23040**. Conclusion [O]: the RequireHardware decoder's
  reference read does NOT go through the delivered output buffer —
  VideoToolbox keeps an INTERNAL DPB copy and the pool buffers we can
  capture/canary/release are staging copies only; dart-avd never re-reads
  pages userspace can write CPU-side through the VT path. **The
  VideoToolbox route to the §4B stale-mapping condition is closed [O]** —
  this also retroactively explains the purgeable no-op and the poolflush
  fresh-page remap. Remaining routes [D]: (a) app backgrounding
  (system-driven reclaim of the staging surfaces), (c) AppleJPEGDriver
  IOKit submission — direct driver-level control of the actually
  device-mapped buffers (open at all types 0–7 [O]). Evidence:
  `results/race_formation_modes_2026-10-26.txt` (MODE: pref section).
- **§4B DMA client survey complete — all container-reachable paths closed [O, 2026-10-28]:**
  Exhaustive type-sweep of all 8 DART-id-bearing IOKit services from uid=501 (iPhone14,6,
  24A446); results are live on-device via `probe -types <svc>` in the SPBY Helper shell:

  | DART id | IOKit service | Verdict |
  |---------|--------------|---------|
  | 0x04 (usb) | AppleUSBHostController | BadArgument all types 0–7 |
  | 0x05 (dcp) | IOMobileFramebuffer | opens 0–7; sel6 BadArgument; IOSurface pages WIRED |
  | 0x0b (isp) | AppleH13CamIn | **Unsupported all types 0–7** [O] |
  | 0x0d (avd) | AppleAVD | NotPrivileged all types 0–7 |
  | 0x0f (ane) | H11ANEIn | **Unsupported all types 0–7** [O] |
  | sgx (gpu) | AGXAccelerator | type 1 opens; Metal → IOSurface pages WIRED |
  | jpeg | AppleJPEGDriver | opens 0–7; encoder gated on `com.apple.applejpegdriver.poweron` |
  | dart-pmp/aop/sio | (none) | no user client |

  Additionally confirmed 2026-10-28 [O]: `kIOSurfaceMemoryRegion` (external-backing
  IOSurface) does NOT use the caller's anon mmap as its physical backing — the IOSurface
  allocates its own wired pages internally (`surfSentinel=0x00000000` with mmap sentinel
  `0xbeefcafe` written before `IOSurfaceCreate`); the anon mmap pages themselves are
  also WIRED (`wiring=WIRED(madvise-noop)`, `MADV_FREE_REUSABLE` a no-op). This closes
  both sub-paths simultaneously. Command: `surfoext` in the SPBY Helper shell.

  **Summary [O]:** EVERY container-accessible DMA path uses wired IOSurface pages or is
  entitlement/type-gated. The §4B stale-mapping condition cannot be formed from uid=501
  without the `com.apple.applejpegdriver.poweron` entitlement (JPEG path), which requires
  kwrite32 (stage C), which requires the race hit, which requires §4B — **the circular
  dependency is confirmed structural [O]**. Remaining routes [D]: (a) backgrounding-
  triggered system VM reclaim (requires JPEG DMA for the initial mapping → still circular),
  (b) real stage B **in kernel context** plus kern rw (bypasses the JPEG/stage-C circle) —
  **not available today**: the planned lockdown kernel agent (`com.apple.sptm-jb.staging`
  in `sptm_jb.py`) was **never implemented or shipped**; see `docs/OPERATIONAL_TRUTH.md`.

  **2026-11-04 campaign addendum [O]** (`results/CAMPAIGN_20261104.md`): foreground
  **pressureios/maphold/iosurface EMPTY** do reclaim or empty IOSurface backing, and
  **noCopyDrain** holds ~1.5 GB before munmap+spray — all with **real AGX blits**
  (`hardware_measurement: true` where applicable). Readbacks stay **canary**;
  **`pte_structured=0` everywhere** (scaler path may report `pte` verdict without
  structure — not a hit). Reclaim ≠ observed stale **kernel PT** content on dart-sgx.

## 7. Negative control and the 27.2 corollary

- **Control:** repeat the campaign on 27.2 (24B5099f) via the **GPU/sgx path**
  — the one instance with verification enabled — expect ≈0 hit rate [D].
  - **2026-10-26 note [O]:** the *final* iOS 27.2 has shipped (security
    advisory published). All our fixed-side artifacts (SPTM-820.40.23,
    24B5099f DeviceTree) come from the **beta** IPSW. Before running this
    control, re-verify the SPTM hash and DT knob state against the *final*
    27.2 IPSW; if the SPTM image differs from `sptm_27.2.bin`, re-run the
    FINDINGS diff. Advisory cross-reference:
    reports/IOS27.2_advisory_crossref.md — no 27.2 CVE names
    SPTM/DART/GMMU, so the retype hardening appears uncredited [I].
- **Corollary:** repeat on 27.2 via any DART whose node lacks
  `verify-gmmu-tlbis-at-sync` (§2.2). A nonzero hit rate there is a *new
  finding*: the shipped fix is device-tree-scoped [I→D].

## 8. Risks and collateral

Corrupting live protected pages (esp. PT pages) panics the device — expected
on a dev unit, budget for reboots. DAPF-blocked accesses look like misses
unless faults are distinguishable (§3.2). Single-shot windows make iteration
slow; variant W mitigates. Other DMA engines on the same DART can cause
spurious hits — keep the SID otherwise idle.

## 9. What this document does not claim

No measured hit rate, no device-executable code, no pinned page-type
identities, no resolved knob state, no demonstrated bypass. **CVE mapping
(as of 2026-10-26):** the published iOS 27.2 advisory contains no
SPTM/DART/GMMU entry, so no CVE can be claimed for the retype hardening —
see reports/IOS27.2_advisory_crossref.md. Several 27.2 CVEs do sit on our
§3.1 client stacks (USB, ANE, IOSurface, AVEVideoEncoder, IOMFB) and are
therefore present as independent bugs on 24A446; none affects the campaign
design.
Every [D] step is unexercised. Per METHODOLOGY §8, the hardware campaign
reports to Apple first via a separate channel; this design may ship with that
report as the proposed validation plan, without operational code.

## 10. Immediate next steps (runnable today, in order)

1. Parse the **24B5099f** DeviceTree; list `verify-gmmu-tlbis-at-sync` for every dart node → decides §2.2.
2. Parse the **24A446** DeviceTree (from `vuln-27.0.1.ipsw`); list `issue-gmmu-tlbis-at-retype`, `allow-pte-remap`, `relaxed-rw-protections` per dart node → decides §2.1 and whether the §3.4 config-combo widening applies to any instance.
3. Decompile old `sptm_retype` (`0270e8d9c`) else-branch (`flag_0x80` clear) → what retype does with a GMMU-mapped CPU page when the drain knob is off.
4. Decompile `AppleT8110DART.kext` (24A446 kernelcache, `diff-out/…/KEXTS/`) → `IODARTClient` selector surface + entitlements. — **DONE [O]**, see reports/dart_userclient_audit_24A446.md: introspection-only, no userspace map/unmap; §3.1's "trivial 4A" hypothesis closed. Next: audit the IOUSBHostFamily user-client surface (dart-usb fire path) incl. entitlements.
5. Pin page types 11/17/35/37 (descriptor vtables + XNU-side callers of the retype selector).
6. Recreate the README-listed lab scripts that are missing on disk (`macho_metadata.py`, `diff_ghidra_exports.py`, `run_lab.sh`, tests) so the package is reviewer-verifiable again.
7. Extend the sim with the δ parameter and §4D verdict classes (shared schema with the hardware campaign).
8. Device recon: dump DAPF slices for all 8 responding DARTs via `IODARTClient`/IORegistry.
9. **New (2026-10-26, advisory):** fetch the **final** 27.2 IPSW (iPhone14,6); re-verify `sptm_27.2.bin` hash and 24B5099f DT knob state against it; re-run the FINDINGS diff if the SPTM image differs. See reports/IOS27.2_advisory_crossref.md §3.
