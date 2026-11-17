# Crosswalk: [Ping-2o/duper-cves](https://github.com/Ping-2o/duper-cves) ↔ sptm-lab (24A446)

**Their builds:** iPhone17,5, **24A435 → 24B115** (27.0 RC → 27.2 RC).  
**Our device:** iPhone14,6, **24A446** (27.0.1 — same vulnerable *generation* as 24A435 for most dyld/kext fixes).  
**Their product:** fix-diff localization from Apple’s patches — **analysis only**, no committed seeds/PoCs.

Label: **[O]** if we independently confirmed on MiPhone or our pinned KC; **[I]** if ported from their receipt; **[E]** external (duper-cves) only.

---

## Already exercised in this repo [O]

| CVE | duper-cves bucket | Our status |
|-----|-------------------|------------|
| **113910** | [`08_compression_113910`](https://github.com/Ping-2o/duper-cves/tree/main/08_compression_113910) — ChunkCompression under-produce | **`decmpfs`**, `DecmpfsSweep.swift`, chain S2b — leak works; read-only |
| **112621** | [`02_image_libarchive`](https://github.com/Ping-2o/duper-cves/tree/main/02_image_libarchive) — LP `encodeNextFrame` gate | **`lpheic`** (can crash app; chain skips) |
| **112477** | [`11_kext_oob`](https://github.com/Ping-2o/duper-cves/tree/main/11_kext_oob) — IOSurface pending-list race | **`ioscall 17`** succeeds; no kwrite — graphics-adjacent |
| **112696 / 84494** | [`11_kext_oob`](https://github.com/Ping-2o/duper-cves/tree/main/11_kext_oob) — ANE | We **closed** via `uc_flow_audit` on **H11** kext [O] — they cite **H16** on 17,5; re-verify on t8110 before dismissing |

**112611 (QuickLook shading)** — credited to Ping-2o in our **`qltest`** / `ShadingSelftest`; **not** listed as its own row in their README table (likely under ImageIO/PDF families in `01_imageio`).

**112706 (CoreMedia bytestream XPC)** — our **`fdleak`**; their repo has **`05_coremedia_112688`** for a **different** line (Dolby Vision RPU **ACE**, not fdleak).

---

## High-value gaps — not wired in JBApp yet

### 1. **CVE-2026-112507 — fork in localization** [I]

| Source | Claimed fix carrier |
|--------|---------------------|
| **sptm-lab triage** (`reports/cve_priority_triage_27.0.1.md`) | NECP **`necp_set_socket_resolver_signature_from_parameters`** TLV parser |
| **duper-cves `09_kernel_uaf`** | **`ipc_port` request-table index validation wave** — Site 2 = bounds computed then **discarded**, **OOB write** on free path; “strongest shape match for 112507 write kernel memory” [E] |

Both can be true (advisory bundles multiple bugs). **Action:** treat **`necpfuzz`** as NECP-only; add a **separate** host track: disasm `ipc_port` request-table consumers on **`kernel-24A446.decompressed`** and compare assert/`ipr != NULL` presence vs 27.2. They reference a device oracle **`k_ipc1_racer.c`** (27.0 abort vs 27.2 `brk`) — not in our tree.

### 2. **CVE-2026-112515 — IOHIDFamily caps-table index** [E]

- Kernel **OOB read** (and disclosure into HID element data) from serialized **`"hid "`** preparsed container.
- **Bonus [E]:** they claim **4 sibling lookups unguarded in both 24A435 and 24B115** — potential **0-day siblings**, not just 27.0.1 backport.
- **Reach [I]:** peripheral / descriptor injection path; not proven from uid 501 app on MiPhone.
- **Not graphics.** No `IOHID` fuzz harness in SPBY Helper today.

### 3. **CVE-2026-112688 — CoreMedia Dolby Vision RPU (advisory “ACE”)** [E]

- **`05_coremedia_112688`**: three OOB writes in **`hevcbridgeParseVdrDmDataPayloadExMetadataBlocks`**; DOVI MP4/MOV/HLS reach.
- Distinct from **112706 fdleak**. Highest-impact **non-kernel** ACE-shaped parser if a container app can feed DOVI bitstreams without entitlement.

### 4. **CVE-2026-112479 — USB CDC-NCM NTB parameters** [E]

- [`07_usb_112479`](https://github.com/Ping-2o/duper-cves/tree/main/07_usb_112479): poisoned **`GET_NTB_PARAMETERS`** alignment → divide-by-zero / bad NTB builder.
- Needs **gadget** answering CDC-NCM control transfers — not the same as opening `AppleUSBHostController` type 0 from app [O blocked].

### 5. **Credit-engine siblings (unfixed in 27.2 per them)** [E]

- IOHID **4/6** lookup sites still unchecked.
- libarchive RockRidge infinite loop (upstream fixed, Apple didn’t take).
- ImageIO **`_APPx::writeToStream`** siblings, etc.

Full list in their README “credit engine” section.

---

## duper-cves map vs our non-graphics scout

| Bucket | CVE count | Fit for MiPhone14,6 without AGX/IOSurface focus |
|--------|-----------|---------------------------------------------------|
| 08 compression | 1 | **Yes** — done |
| 02 libarchive / LP | 4 | **Partial** — 112621 only |
| 09 kernel UAF/OOB | 13 | **Yes** — **ipc_port** >> NECP-only story |
| 06 IOHID | 1 | **Yes** — kernel read/disclosure |
| 07 USB | 1 | **Hardware-dependent** |
| 05 CoreMedia ACE | 1 | **Yes** — media parser, not GPU |
| 03 audio / 04 fonts / 01 ImageIO | many | **Yes** — file-driven; need seeds (recipes in FINDINGS.md only) |
| 10 video codecs | 9 | **Mostly graphics/VT** — deprioritize per operator |
| 11 kext_oob | 7 | **Mixed** — GPT scan, HFS userspace, ANE, IOSurface |
| 12 app userspace | 7 | **Partial** — LC3/Calendar/SpringBoard often need system XPC |

---

## Test results [O] — 2026-11-04

See **`results/duper_leads_test_20261104.md`**: host ipc_port + IOHID A/B confirmed; device `dupertest` + `necpfuzz` run. **112688** stub faults in CoreMedia (trapped); **112515** not triggered from open-only; **ipc_port** device race not run.

---

## Practical next steps (this lab)

1. **Host:** On `lab/kc/kernel-24A446.decompressed`, locate **`ipc_port.c`** assert strings / request-table `ubfiz #4` sites [D] — reconcile 112507 with duper-cves Site 2 disasm pattern (don't assume NECP alone).
2. **Host:** IOHIDFamily on 24A446 KC — port their **caps-table** function fingerprint (`idx*0x14+8`) via `lab/kc_dart_diff`-style kext extract if not already carved.
3. **Device (authorized):** If DOVI sample can be built from FINDINGS recipe → minimal **CoreMedia parse** probe in app (no new kernel agent).
4. **Do not** treat duper-cves **82/161** score as MiPhone confirmation — builds differ (**24A435 vs 24A446**); use their **vmaddr** as hunt hints, re-pin on t8110 KC.

---

## References

- Upstream: https://github.com/Ping-2o/duper-cves  
- Our scout: `reports/NON_GRAPHICS_VULN_SCOUT_20261104.md`  
- Our 112507 NECP track: `JBApp/NECPProbe.swift`, `reports/iodart_got_helpers_24A446.md` (orthogonal)
