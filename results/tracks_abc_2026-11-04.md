# Tracks A + B + C — 2026-11-04

Operator request: run all three kernel-write-adjacent hunts.

---

## A — ANE (Neural Engine) IOKit surface

**Host [O]**
- `lab/kc/ane_selector_map.py --audit` → **11 selectors** at `0x7dcf878`; evidence `results/ane_selector_map_24A446.txt`
- `uc_flow_audit` depth 5 → **57 functions, 988 store sites, 0 violations** (reconfirms STATUS 137)

**Device [O]** (MiPhone, fuzzsvc 25s, selectors 0..15, generic shapes)
- `H1xANELoadBalancer` type **1** opens
- Only **sel 1** and **sel 10** return success with generic fuzz shapes (same as item 129)
- **No crash, no privileged return, no write primitive observed**

**New in repo (needs Xcode install on phone)**
- Shell command **`anefuzz`** — exact-size probe for all 11 selectors (matches KC table)

**Verdict [O/I]:** Advisory “write kernel memory” on ANE is **not** reachable as an over-write from the app client under the same audit lens that closed IOSurface. Device fuzz does not contradict that; **`anefuzz`** is the definitive live check once installed.

---

## B — decmpfs 113910 leak + pairing

**Host [O]**
- `lab/decmpfs_leak_pair.py` on 90 archived `results/decmpfs_reads/*.bin`
- **No** stable kernelcache-shaped qwords in archived blobs; `chunked-produce0-one` **varies** per run (8 hashes / 8 runs)
- decmpfs **write path** remains **closed negative** (STATUS 105)

**Device [O]** (fresh)
- `decmpfs repeat 3 chunked-produce0-one`
- r1: **131072 B read**, classifier flagged **kernel-data/other** samples including  
  `+0x6a60=0xfffffffc00205d00`, `+0x6b00=0xffffffff81000b00`, etc.
- r2/r3: no KR line printed (content still leaked; layout shifts)

**Verdict [I]:** 113910 is a real **kernel memory read** into userspace — useful to **de-randomize** a *second* bug, **not** a kernel write. Pairing targets remain: **IMF/DCP race**, **QuickLook shading (userspace)**, **IOSurface UAF** — none closed as uid0 chain.

---

## C — SPTM / page-table pool separation

**Host [O/I]**
- `lab/kc/sptm_pt_source_hunt.py` → `results/sptm_pt_source_hunt_24A446.md`
- XNU strings pin **`sptm_get_page_table_refcnt`**, **`pmap_init_pte_page`**, **`alloc_ptd`**, **`zone_submap_alloc_sequestered_va`**
- **Reading [I]:** page-table pages are allocated through **pmap/SPTM bookkeeping**, not the **user anon / AGX-pinned** pool your TOCTOU spray draws from — consistent with **0 structured PTE** after maphold/noCopy/gcprobe [O device]

**Next RE (not executed this pass)**
- Xref `sptm_get_page_table_refcnt` in KC; map `pmap_frame_type` 20 (`XNU_PAGE_TABLE`) alloc callers
- Ghidra/REA on SPTM `sptm_retype` + gate `0x270dc7b0` (firmware, not KC)

**Verdict [I]:** Track C explains **why more spray is unlikely to help** until the campaign **grooms a PT consumer** or gets **kernel code** — not a new shortcut to kwrite today.

---

## Summary table

| Track | Kernel write found? | What you got |
|-------|---------------------|--------------|
| **A ANE** | **No** | Table mapped, audit clean, live fuzz benign |
| **B 113910** | **No** (read only) | Fresh leak bytes; pairing still needs bug #2 |
| **C SPTM/PT** | **No** | Pool-separation hypothesis strengthened |

**Still the only designed kernel touch in-repo:** SPTM TOCTOU → stale DMA → structured PTE → §4E (blocked at structured PTE).

**Install note:** `anefuzz` + `helper start` require **signed Xcode Run** to hit the phone.
