# IPSW vulnerability audit — iOS 27.0.1 (24A446, iPhone14,6)

**Status:** consolidated vulnerability analysis of the lab's IPSW corpus,
per BYPASS_DESIGN §10 (steps 1–4 follow-on) and the advisory cross-reference
(`IOS27.2_advisory_crossref.md`). All claims are **[O]** (observed from
binaries on disk) or **[I]** (inference) per the lab's labeling convention.
No device-executable code or measured exploit result is claimed.

## 1. Inputs and provenance (verified)

| File | iOS | Build identity | Kernel version | Release type |
|---|---|---|---|---|
| `vuln-27.0.1.ipsw` (10 GB) | 27.0.1 | iPhone14,6 / D49AP / t8110 | 13432.2.10~2 | Release (**24A446**) |
| `iPhone14,6_27.2_24B5099f_Restore.ipsw` (10 GB) | 27.2 | iPhone14,6 / D49AP | 13432.40.177.0.3~16 | **Beta** (`Ap,OSReleaseType = "Beta"`) |

**⚠ Provenance finding [O]:** the 27.2 IPSW on disk is a **beta** build
(24B5099f). BYPASS_DESIGN §7/§10 step 9 require re-verifying the SPTM image
hash and the 24B5099f DeviceTree knob state against the **final** 27.2 IPSW
before treating any 27.2 conclusion as shipped. Until then every "fixed in
27.2" statement below means "fixed in the 27.2 *beta* (24B5099f)".

Both `DeviceTree.d49ap.im4p` blobs were extracted (one per IPSW) and match
the already-parsed copies under `reports/recon-24A446/` — the knob-state
results (§2.1 variant **W**; GPU-only `verify-gmmu-tlbis-at-sync` in 27.2)
stand for these images.

## 2. The vulnerabilities, ranked

### V1 (primary, confirmed by binary evidence): SPTM DART/GMMU page-retype race

- **Present in:** 24A446 (SPTM-820.0.22) **[O]**
- **Mechanism:** retype path publishes a protected page type from CPU-side
  refstate only (`0270dc7b0`, no IOMMU read-refcount term); the GMMU TLBI it
  can issue is followed by a status-token poll with no completion check; the
  UAT critical section is a single-flag "lock." 24A446's DeviceTree has **no**
  `issue-gmmu-tlbis-at-retype`, so retype-time drain is off (variant **W**:
  stale device translation survives until that DART's next flush) [O].
- **Fixed in:** 27.2 beta via three legs (`iommu_read_refcnt` gate `0270dd084`,
  TLBI verification `0270e96f8`/`0270ad8f0`, Dekker gate+lock `0270b0eb8`) [O].
- **CVE status [O]:** the 27.2 advisory names no SPTM/DART/GMMU component —
  the hardening is **uncredited/unannounced**. Not claimable as any CVE.
- **Trigger path (§4C):** must ride a real DMA driver stack. `IODARTClient`'s
  selector surface (one selector, introspection-only — see
  `dart_userclient_audit_24A446.md`) is a dead end; **IOUSBHostFamily**
  (dart-usb) is the primary fire path and its user-client surface is the
  current critical-path item.

### V2–V5 (advisory-confirmed CVEs on the §3.1 client stacks, all unfixed in 24A446)

Every CVE fixed in 27.2 is present (unfixed) in 24A446. Those landing on the
campaign's own DART client stacks [O — advisory; see §2 of
`IOS27.2_advisory_crossref.md` for full table and caveats]:

| # | Component (DART stack) | CVE (27.2) | Impact (Apple wording) |
|---|---|---|---|
| V2 | IOUSBHostFamily (`dart-usb`, primary §4C) | CVE-2026-112479 | malicious USB device: OOB read of kernel memory |
| V3 | AppleH11ANEInterface (`dart-ane`, secondary) | CVE-2026-112696, CVE-2026-84494 | app: OOB writes / kernel memory corruption |
| V4 | IOSurface (backing store for `dart-avd`/`jpeg`/`ave`) | CVE-2026-112477 | app, race: kernel memory corruption |
| V5 | AppleMobileDispH14P-DCP (`dart-dcp`, tertiary) | CVE-2026-112459 (+AVE/CoreMedia entries) | app, race: kernel memory corruption |

These are *independent* bugs, not the retype race; none of them changes the
campaign design, but V3/V4 corroborate that the ANE and IOSurface client
stacks are app-reachable with kernel-RW-grade impact on 24A446 [I].

## 3. New kernelcache diff work (this audit)

Tooling added: **`lab/kext_func_diff.py`** — locates a kext in both
decompressed kernelcaches (`find_fileset_entries`), extracts
`__TEXT_EXEC.__text`/`__TEXT.__cstring`, disassembles with capstone, and
canonicalizes absolute VM addresses to (section, offset) — with
`adrp`+`add`/`adrp`+`ldr` register folding — so functions hash stably across
builds. Used against `lab/kc/kernel-24A446.decompressed` (27.0.1) vs
`lab/kc/kernel.decompressed` (27.2 beta):

| Kext | Δ__text | Δinsns | Similarity | Δcstrings | Assessment |
|---|---|---|---|---|---|
| com.apple.iokit.IOUSBHostFamily | +0xf0 | +58 | 0.893 | +2 (both `kPortStatUSB3LinkFailureCount*` — feature) | small; biggest pure insert = 32 insns of added vtable calls; **no security-shaped signature** |
| com.apple.iokit.IOSurface | +0x18 | **+6** | 0.945 | **0** | **surgical**: exactly three pure inserts (+4/+2/+2), each a new `ldrb w8,[x,#0xf1]; tbz` gate + error code — best candidate region for the CVE-2026-112477 race fix |
| com.apple.driver.AppleH11ANEInterface | +0x9b18 | +8905 | 0.594 | +70/−19 (new file `ANEScheduler/ANEEvent.cpp`) | feature churn dominates; instruction-level CVE pinning impractical without symbols |
| com.apple.driver.AppleMobileDispH14P-DCP | +0x11c8 | +1087 | 0.853 | +45/−6 (all `AED … dual-pipe shim` feature strings) | feature churn dominates |

Diff artifacts: `lab/tmp_work/*_insn_diff.txt` (instruction-granularity,
context-annotated). Caveats: candidate regions are *candidates* — without
symbolized disassembly (Ghidra headless, as used for SPTM in
`docs/analysis/FINDINGS_27.0.1_to_27.2.md`) the fixes cannot yet be attributed to named
functions, and none should be reported as such. Beta-vs-beta noise
(data-section relayout, stub shifts) is visible in all four diffs and was
the main cost of the instruction-level pass.

## 4. Conclusions

1. **The defensible vulnerability finding remains V1** — the SPTM DART/GMMU
   retype race: present in 24A446, hardened in the 27.2 beta, uncredited in
   the advisory, on a path (variant W) that widens the window to macroscopic
   size, with the fire path pending the IOUSBHostFamily user-client audit.
2. **The 27.2 CVEs on our client stacks (V2–V5) are real, secondary bugs**
   present in 24A446; the IOSurface diff (+6 insns, three flag gates) is the
   most tractable next target for a named-function 1-day analysis.
3. **All 27.2 conclusions are beta-scoped** — fetch the final 27.2 IPSW and
   re-verify SPTM hash + DT knobs before relying on them (§10 step 9,
   still open).

## 5. Next steps

1. Symbolize (Ghidra headless) the IOSurface insert regions (insns 31811 /
   31961 / 38588 in the 24A446 stream) → attempt named-function attribution
   of CVE-2026-112477.
2. Audit IOUSBHostFamily user-client selector surface + entitlements in
   24A446 (unchanged critical path for §4C).
3. Fetch final 27.2 IPSW; re-verify SPTM-820.40.23 hash and 24B5099f DT knobs.
4. Only after real §4C fire-path hits: §4E write path → kernel primitive.
