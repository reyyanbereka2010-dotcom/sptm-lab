# Page-table source hunt — XNU 24A446 (host)

**Question [I]:** Why do freed user/IOSurface pages not recycle into PT
pages during TOCTOU spray? This scan finds *kernel text clues*, not proof.

Image: `/path/to/sptm-lab/lab/kc/kernel-24A446.decompressed` (67403776 bytes)

## Pattern `sptm_get_page_table_refcnt`
- `sptm_get_page_table_refcnt` @ file `0x51951` (~ `0xfffffff007055951`)

## Pattern `pmap_init_pte_page`
- `pmap_init_pte_page(): no PTD for pa"` @ file `0x509cd` (~ `0xfffffff0070549cd`)

## Pattern `alloc_ptd`
- `alloc_ptd && startup_phase < STARTUP_SUB_PMAP_STEAL && "pmap_init_pte_page(): no PTD for pa"` @ file `0x50995` (~ `0xfffffff007054995`)

## Pattern `page_table`
- `page_table` @ file `0x45eab` (~ `0xfffffff007049eab`)
- `page_table_refcnt` @ file `0x5195a` (~ `0xfffffff00705595a`)

## Pattern `pagetable`
- `pagetable_mask` @ file `0x3fb56` (~ `0xfffffff007043b56`)
- `PageTableMemory entry

` @ file `0xb5a29` (~ `0xfffffff0070b9a29`)
- `PageTableMemory` @ file `0xb5a49` (~ `0xfffffff0070b9a49`)
- `PageTablePhysicalBaseAddress entry %u

` @ file `0xb5b3e` (~ `0xfffffff0070b9b3e`)
- `PageTablePhysicalBaseAddress` @ file `0xb5b69` (~ `0xfffffff0070b9b69`)
- `PageTableEntry entry 0x%llx

` @ file `0xb5bf1` (~ `0xfffffff0070b9bf1`)
- `PageTableEntry` @ file `0xb5c12` (~ `0xfffffff0070b9c12`)
- `PageTable()` @ file `0x11c0f3` (~ `0xfffffff0071200f3`)
- `PageTableEntryFlags)` @ file `0x11e620` (~ `0xfffffff007122620`)
- `PageTables(const IOVirtualAddress, const IOByteCount)` @ file `0x1204c5` (~ `0xfffffff0071244c5`)
- `PageTable failed
` @ file `0x8391dc` (~ `0xfffffff00783d1dc`)
- `PageTableEntryEy�` @ file `0x3fbf1c9` (~ `0xfffffff00afc31c9`)
- `PageTableMemoryEv�` @ file `0x3fbf378` (~ `0xfffffff00afc3378`)

## Pattern `zone.*page.?table`
- `zone_validate_element` @ file `0x52102` (~ `0xfffffff007056102`)

## Reading for TOCTOU campaign [I]

1. **`sptm_get_page_table_refcnt`** — SPTM-side bookkeeping for PT pages;
   retype path on 27.2 adds IOMMU refcount gate (WRITEUP). User anon
   frames and SPTM PT pages are likely **different pools** (matches 0/1024
   structured observations on device [O]).
2. **`pmap_init_pte_page` / `alloc_ptd`** — XNU allocates PTD/PT pages via
   pmap layer, often from **sequestered / steal** paths at boot — not the
   same free list as `munmap`’d AGX-backed user pages [I].
3. **`zone_submap_alloc_sequestered_va`** — explicit sequestered VA for zones;
   supports pool-separation hypothesis over sample-size alone.

## Next RE steps (not run here)

- Xref `sptm_get_page_table_refcnt` callers in KC; compare to
  `pmap_frame_type_for_pte` / type 20 (`XNU_PAGE_TABLE`) allocation sites.
- SPTM image: `sptm_retype` + gate `FUN_0270dc7b0` eligibility for types
  11/17/35/37 — who invokes retype from XNU (TXM handoff path).
- Device: groom **kernel PT consumer** (not user spray) — blocked until
  a leak or kernel code execution exists.
