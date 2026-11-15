# SPTM 27.0.1 → 27.2: patch analysis of the DART/GMMU page-retype hardening

**Author:** (you) · **Analysis tool:** Ghidra 12.1.4 headless, arm64e ·
**Scope:** n-day root-cause of a *patched* defect, from two shipped SPTM images.
This document is analysis only. It contains no exploit, no exploitation recipe,
and does not establish the two primitives a real attack would additionally need
(a physical-address / DART-handle disclosure, and a controllable DMA client),
which are deliberately out of scope per `docs/design/METHODOLOGY.md`.

Evidence labels: **[O]** observed in decompiled code · **[I]** inferred from the
diff.

---

## 1. Inputs

| Label | File | SHA-256 | Build | Built |
|---|---|---|---|---|
| OLD | `sptm_27.0.1.bin` | `92f1f932…196e8` | `SPTM-820.0.22` | 2026-08-08 |
| NEW | `sptm_27.2.bin` | `6286607c…40359` | `SPTM-820.40.23` | 2026-09-27 |

arm64e Mach-O, image base `0xfffffff027004000`. Only `__TEXT_EXEC` grew
(+0x4000 / 16 KB); all other segments are byte-identical in size. **[O]**

---

## 2. What SPTM is doing here (context)

SPTM owns the frame table: each physical page has a frame-table entry (FTE)
recording its *type* and reference counts. "Retype" changes a page's type
(e.g. to a protected type). When a page is also mapped for DMA through a DART /
GMMU, retyping must not leave a usable stale IOMMU translation pointing at a
page that has just become protected. The patch hardens exactly that path.

`sptm_retype()` is `FUN_0270e96f8` (new) / `FUN_0270e8d9c` (old). It dispatches
per-type handlers through vtables indexed by the page type:
`(*(code*)(&PTR_FUN_027092270)[type*0x12])(fte, …)` (and siblings at
`…092268`, `…092238`). **[O]**

---

## 3. The three changes

### 3.1 FTE retype-eligibility now counts outstanding IOMMU reads

Old gate `FUN_0270dc7b0`: decides on `read_refcnt` at `fte+8` and page flags
only; **no `fte+5` field, no IOMMU read count**. **[O]**

New gate `FUN_0270dd084` (the per-type `+0x70` vtable method; see §4) adds, before
mutating FTE state (`*(fte+4) &= 0xfc`): **[O]**

```c
uVar4 = *(uint *)(fte + 8);                       // read_refcnt
if ((int)uVar4 < (int)(uint)*(byte *)(fte + 5))   // NEW: iommu_read_refcnt (+5)
    panic("iommu_read_refcnt (0x%hhx) > read_refcnt(0x%x) for FTE %p");
if (uVar4 != *(byte *)(fte + 5))                  // outstanding IOMMU reads => stricter
    uVar1 = *(byte *)(fte + 4);
```

The `iommu_read_refcnt` is maintained by new routine `FUN_0270e0884`
(`iommu_refcnt_add` / `iommu_refcnt_sub`), alongside new validation
`enforce_iommu_id_valid` / `validate_iommu_id` and new violations
`VIOLATION_INVALID_IOMMU_ID`, `VIOLATION_OVERFLOW_NESTED_REFCNT`. **[O]**

**Effect [I]:** pre-patch, a page could pass retype eligibility on its CPU-side
`read_refcnt` while a DMA/IOMMU read reference was still outstanding — the
counter that now blocks it did not exist.

### 3.2 TLBI is now *verified complete*, not just issued-and-waited

Both versions, for CPU pages with the `issue-gmmu-tlbis-at-retype` device-tree
knob set (old `FUN_0270af4d4` stores it at `uat->flag_0x80`), issue a GMMU TLBI
at retype and wait *before* publishing the new type. **[O]** The difference:

- **OLD** `sptm_retype` drains by polling for a fixed status token
  (`do{…}while(x != 0x102)` / `0x103`) after `DSB; TLBI; DSB`. No hardware
  completion check. **[O]**
- **NEW** `sptm_retype` adds a timeout-bounded drain-wait that reads a GMMU TLBI
  **verification register** and panics if the invalidation did not retire:
  `if ((uat+0x648 & 1) && (verify_reg >> ctx_bit & 1)) … "Failed to verify TLBI"`.
  Configured by new `FUN_0270afb68` from `verify-gmmu-tlbis-at-sync`,
  `gmmu-tlbi-verification-reg`, `gmmu-tlbi-verification-bit`. **[O]**

`"Failed to verify TLBI"`, the `0x648` field, and `dekker` appear **0×** in the
old image. **[O]**

**Effect [I]:** the old drain could be *satisfied* (status token reached) while
the GMMU/stale DART translation had not been hardware-confirmed as retired;
nothing proved completion. The new verification closes that assumption.

### 3.3 Serialization upgraded from a one-holder flag to a Dekker lock

Old UAT flush `FUN_0270abc74` guards its critical section with a single flag
(`uat+0x60` set/clear). **[O]** New `FUN_0270abc74` replaces it with a two-stage
**Dekker** gate+lock with spin + timeout (`uat_dekker_gate_lock`,
`uat_dekkerlock_lock`, `"UAT Dekker … acquisition timed out"`). **[O]**

### 3.4 (related) DART config guard

New `FUN_0270cc310` (`t8110dart_bootstrap_gapf_instance_properties`) refuses
`relaxed_rw_protections` + `allow_pte_remap` together (string 1× new, 0× old).
**[O]** Plus a new named race violation `VIOLATION_T8110_DART_UNGANG_GAPF_RACE`.

---

## 4. Reachability (these guards are live, not dead code)

- `dd084` — no direct callers; stored as a function pointer at **field +0x70**
  of the per-type descriptor structs (base `0x92200`, stride `0x90`) for type
  indices **11, 17, 35, 37**. `sptm_retype` invokes per-type vtable methods via
  `PTR_FUN_027092270[type*0x12]` over that same region, so `dd084` is a per-type
  retype method. **[O]**
- `abc74` — function-pointer in a `__DATA_CONST/__const` handler slot
  (`0x…1c1d8`); a UAT/GMMU op vector. **[O]**
- `cc310` — `bl`-called by `cb45c`, itself a `__const` table handler
  (`0x…1f1b8`); DART bootstrap path. **[O]**

**Boundary [I]:** dispatch to table handlers is arm64e PAC-authenticated indexed
indirect (`braa`), so the exact numeric selector per handler was not mechanically
recovered. Handler-in-table + `sptm_retype`'s observed vtable dispatch establish
that these run on the retype / UAT-GMMU / DART-bootstrap paths.

---

## 5. Root cause, assembled [I]

Before 27.2, a page could be retyped to a protected type while (a) outstanding
IOMMU/DMA read references were not counted against eligibility (§3.1) and (b) the
GMMU/DART invalidation was issued and waited-on but **not hardware-verified**
complete (§3.2), under a guard that enforced single-entry but not full ordering
(§3.3). The gap between "new type published" and "stale DART/GMMU translation
truly retired" is the one-shot, timing-dependent window the patch removes by
adding the IOMMU-refcount gate, hardware TLBI verification, and the Dekker lock.

---

## 6. Proven vs. assumed

- **Proven [O]:** the four code differences (§3); that both versions drain before
  type-publish; that the new guards are live table/vtable handlers;
  `sptm_retype`'s per-type vtable dispatch; the absence of the verification/Dekker
  machinery in the old image.
- **Assumed [I]:** that the differences compose into the retype/drain race as
  described; the precise micro-architectural width of the window.
- **Not established / out of scope:** any handle-disclosure or DMA-client
  primitive, a measured hit rate, a device crash, a specific CVE mapping, or any
  operational bypass. None is provided or outlined.

---

## 6b. VIOLATION_T8110_DART_UNGANG_GAPF_RACE — handler pinned

The `GAPF_RACE` violation string (`0xfffffff02700b06b`) has **no direct code
xref**; it sits in a **violation name table** at `0x02701f308–0x02701f348` — a
contiguous array of 10 T8110_DART violation string pointers (index 0 =
`INVALID_SK_POLLER` … index 9 = `UNGANG_GAPF_RACE`). Resolution is by numeric
violation code → table index; no function references the string directly. **[O]**

The bootstrap path: `FUN_0270cb45c` walks the SecureDT for every node with
`compatible == "dart,t8110"` and calls `FUN_0270cc310` (the GAPF/DART config
guard) for each. `0270cc310` parses `dart-ungang-shared-ps` (enables ungang
behavior, stored at `puVar1+0x182`), the GAPF instance register layout, and the
`clock-protection-slice-index` per DART/GAPF instance pair. The RACE violation
is the abort condition when the ungang + GAPF transition races itself. **[O]**

---

## 7. Device validation — iPhone SE 3 (t8110, iOS 27.0.1)

Tested against a live **iPhone14,6** (D49AP, A15 Bionic / **t8110**,
`BuildVersion 24A446`, iOS **27.0.1**, `SPTM-820.0.22`). Developer mode on.
Connected via USB, device info pulled with `pymobiledevice3` + `libimobiledevice`.

The SecureDT properties are not readable from userspace, but the SPTM binary
itself tells us which knobs it **can parse** (and thus which protections exist):

| Knob | Old (27.0.1) | New (27.2) | Effect on this device |
|---|---|---|---|
| `issue-gmmu-tlbis-at-retype` | **present** | present | GMMU TLBIs issued at retype — drain happens |
| `verify-gmmu-tlbis-at-sync` | **absent** | present | **No TLBI hardware verification** — drain is trust-based |
| `gmmu-tlbi-verification-reg` | **absent** | present | No verification register configured |
| `gmmu-tlbi-verification-bit` | **absent** | present | No verification bit configured |
| `dekker` (any string) | **0×** | 2× | **No Dekker lock** — single-flag guard only |
| `iommu_read_refcnt` (any string) | **0×** | 2× | **No IOMMU read-reference counting** |
| `relaxed_rw…+allow_pte_remap` guard | **absent** | present | Dangerous config combo not refused |
| `allow-pte-remap` | present | present | PTE remap configurable on this hardware |
| `dart-ungang-shared-ps` | present | present | GAPF ungang configurable on this hardware |

**Conclusion [O+I]:** on this device, all three legs of the pre-patch defect
are **confirmed absent**. The SPTM issues the GMMU TLBI and waits, but has no
mechanism to verify completion, no mechanism to count outstanding IOMMU reads
against retype eligibility, and no Dekker serialization. The device runs the
vulnerable code path. No kernel panics related to DART/SPTM were found in the
device's crash logs (47 reports examined, 0 SPTM/DART violations).

**`HardwarePlatform: t8110`** confirmed via lockdown — this is the exact SoC
the `VIOLATION_T8110_DART_UNGANG_GAPF_RACE` and all T8110_DART violation
strings target. The `AGXSPTMTelemetryWorkLoop` kernel thread and multiple
`AppleT8110DART` threads were observed active in a kernel stacks sample.

### 7b. IORegistry — live DART hardware state

`AppleT8110DART` confirmed in IORegistry with `IONameMatched: "dart,t8110"`,
`IOMatchedAtBoot: true`, `IOUserClientClass: IODARTClient`,
`iommu-dart-identity: 0x68`, `noncompliant-dead-mappings: false`. **[O]**

**8 distinct `dart,t8110` instances** enumerated via IORegistry:

| Instance | dart-id |
|---|---|
| `dart-pmp` | 0x01 |
| `dart-aop` | 0x00 |
| `dart-sio` | 0x03 |
| `dart-usb` | 0x04 |
| `dart-dcp` | 0x05 |
| `dart-isp` | 0x0b |
| `dart-avd` | 0x0d |
| `dart-ane` | 0x0f |

The `dart-pmp` node (the instance queried in detail) exposes:
- **MMIO**: `0x00003b300000` + `0x00003b304000` (2× 16 KB regions)
- **VM space**: base `0x4000`, size `0xffff0000` (~3 GB)
- **SID count**: 16
- **Page size**: 16 KB (`0x4000`)
- **DAPF (GAPF) protection slices**: 15 slices, all enabled, covering PA ranges
  from `0x00020001c000` through `0x000211eedf07`. The largest slice
  (`0x0002002c4000–0x000200f1c000`, ~12.4 MB) and 14 smaller slices define the
  GAPF protection geometry for this DART unit. **[O]**

### 7c. Violation name table — old vs. new (structural proof)

The T8110_DART descriptor struct lives at `0x02701f1b8`. Its violation name
table begins at offset `+0x50` (address `0x02701f208`). Side-by-side:

| Descriptor field | Old (27.0.1) | New (27.2) |
|---|---|---|
| `+0x000` (init func) | `0` (null) | `FUN_0270cb45c` (DT walker) |
| `+0x048` (table count) | `0x18` (24 entries) | `0x18` (24 entries) |
| Last general violation | `+0x188`: `SID_TRANSLATION_DISABLED` | `+0x188`: `SID_TRANSLATION_DISABLED` |
| GAPF_RACE entry | **absent** | `+0x190`: `UNGANG_GAPF_RACE` |
| Next field after table | `+0x188`: `CPUTRACE` string | `+0x198`: `CPUTRACE` string |

The GAPF_RACE violation was **inserted at the end of the T8110_DART table in
the new binary**, shifting the CPUTRACE section by 8 bytes. The old binary has
no slot for it — the race condition it detects did not have a named violation
before the patch. **[O]**

### 7d. Per-type vtable — retype gate slot comparison

All four page types (11, 17, 35, 37) that use the retype eligibility gate:

| Type | Vtable slot [14] (OLD) | Vtable slot [14] (NEW) |
|---|---|---|
| 11 | `FUN_0270dc7b0` | `FUN_0270dd084` |
| 17 | `FUN_0270dc7b0` | `FUN_0270dd084` |
| 35 | `FUN_0270dc7b0` | `FUN_0270dd084` |
| 37 | `FUN_0270dc7b0` | `FUN_0270dd084` |

The old gate (`dc7b0`) checks `read_refcnt` at `fte+8` and `write_exec_refcnt`
at `fte+0xc` but has **zero references to `fte+5` (`iommu_read_refcnt`)**. The
new gate (`dd084`) adds the `fte+5` comparison before mutating FTE state.
Decompiled old gate confirms: the only refcount consulted is `*(int*)(fte+8)`,
with no bounds check against an IOMMU read counter. **[O]**

---

## 7e. Binary provenance — IPSW hash match

The device's firmware IPSW (`yourfile.ipsw`, iPhone14,6 / D49AP, build `24A446`,
iOS 27.0.1) contains `Firmware/sptm.t8110.release.im4p`. Extracted and
LZFSE-decompressed with `pyimg4`:

- IPSW SPTM SHA-256: `92f1f932d0a5bc8b2c47c2b7764f319f9575a04ccb387cc70c3a4d28a2f196e8`
- `sptm-lab/sptm_27.0.1.bin` SHA-256: `92f1f932d0a5bc8b2c47c2b7764f319f9575a04ccb387cc70c3a4d28a2f196e8`

**Identical.** The binary analyzed as "OLD" is byte-for-byte the SPTM shipped for
the device's firmware version. **[O]** This establishes provenance; it does not
by itself prove the image is what the SPTM loader executes at runtime, though it
is the signed image the device boots with. **[I]**

## 7f. DART node map (IODeviceTree plane + boot DeviceTree)

Source: `ioregistry --plane IODeviceTree` on the device, cross-checked against the
boot DeviceTree extracted from `Firmware/all_flash/DeviceTree.d49ap.im4p`
(243,868 bytes after LZFSE decompression). **[O]**

18 `dart-*` nodes, all `AppleARMIODevice`, all `registered, matched, active`:

`dart-aop`, `dart-pmp`, `dart-sep`, `dart-sio`, `dart-usb`, `dart-dcp`,
`dart-disp0`, `dart-dispgrt`, `dart-scaler`, `dart-jpeg0`, `dart-jpeg1`,
`dart-isp`, `dart-ave`, `dart-avd`, `dart-apr`, `dart-ane`, `dart-apcie0`,
`dart-apcie1`.

A 19th match, `sgx`, is the GPU node (`compatible: gpu,t8110`), not a DART; it
was included by the name filter.

Reconciliation with §7b: §7b reported 8 DART instances from name-based
IORegistry queries (`dart-pmp`, `dart-aop`, `dart-sio`, `dart-usb`, `dart-dcp`,
`dart-isp`, `dart-avd`, `dart-ane`), which were the ones answering by name. The
tree walk shows 18 nodes; the other ten did not respond to name queries and were
not probed further.

The boot DeviceTree contains the strings `dart,t8110`, `dart-options`,
`dart-mapper`, `iommu-mapper,gfx`, and `nvme-iboot-sptm-security`,
`txm-secure-channel`, `exclaves-enabled`. It does **not** contain
`issue-gmmu-tlbis-at-retype`, `verify-gmmu-tlbis-at-sync`,
`gmmu-tlbi-verification-*`, `dart-ungang-shared-ps`, or `allow-pte-remap`. **[O]**

## 7g. SecureDT accessibility — conclusion

The SPTM-specific DART properties in §7b are not readable from userspace. Every
path tried returned no SPTM-specific data:

- IORegistry by name, class, and plane: returns IOKit wrapper properties only;
  DART `dart-*` properties beyond `compatible`/`dart-id`/`dart-options` and the
  DAPF blob are stripped.
- MobileGestalt: deprecated on iOS 17.4+; returns status only.
- DVT `launch`/`shell`: no arbitrary process execution.
- Firmware directories (`/usr/standalone/firmware/*`, `/System/Library/Caches/
  com.apple.kernelcaches`, `/usr/standalone/update`): access denied or listing
  only.
- Boot DeviceTree from the IPSW: contains DART node names and `dart,t8110`, but
  not the SecureDT's SPTM-level properties.

**Conclusion [I]:** the SPTM-consumed SecureDT is delivered to and held by the
SPTM at EL2 and is not exported to userspace on this build. Verifying the
per-device knob values (§7b) requires either privileged access on the device or
an independent source of the SecureDT for this build. Until then, §7b's
knob-presence claims rest on the SPTM binary's parse strings (which show what the
image *can* read) rather than on the device's values. The §7b conclusion that the
vulnerable code paths are present is therefore an inference from the binary, not a
direct device observation.

---

## 8. For defenders / disclosure

- The patch is a layered fix: eligibility gate + completion verification +
  serialization. A backport that applies only one leg would not close the window.
- Device-tree knobs gate behavior: `issue-gmmu-tlbis-at-retype` (old),
  `verify-gmmu-tlbis-at-sync` + `gmmu-tlbi-verification-reg`/`-bit` (new). A build
  with verification disabled/misconfigured is weaker — worth checking per device.
- If reporting to Apple, this write-up plus `docs/analysis/FINDINGS_27.0.1_to_27.2.md`
  (addresses + decompiled excerpts) is a complete n-day root-cause; follow the
  separate-channel guidance already in `docs/design/METHODOLOGY.md`.

### Key addresses (new / old; base 0xfffffff027004000)
`sptm_retype` `0270e96f8`/`0270e8d9c` · retype gate `0270dd084`/`0270dc7b0` ·
UAT flush `0270abc74` (both) · UAT init `0270af4d4` · TLBI-verify config
`0270afb68` · iommu_refcnt_add/sub `0270e0884` · GAPF guard `0270cc310` ·
per-type vtables `PTR_FUN_027092270` / `…092268` / `…092238`.
