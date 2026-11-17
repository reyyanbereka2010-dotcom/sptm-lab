## sptm.t8110.release.im4p

> `Firmware/sptm.t8110.release.im4p`

### Sections with Same Size but Changed Content

- `__DATA_CONST.__const`
- `__LATE_CONST.__late_const`
- `__DATA.__auth_ptr`

```diff

-820.60.12.0.0
-  __TEXT.__cstring: 0x15360
+820.40.24.0.0
+  __TEXT.__cstring: 0x15276
   __TEXT.__const: 0xa74
   __TEXT.__binname: 0x40
   __TEXT.__chain_starts: 0x14
   __DATA_CONST.__const: 0x7b00
   __LATE_CONST.__late_const: 0x70840
-  __TEXT_EXEC.__text: 0x5cdac
+  __TEXT_EXEC.__text: 0x5c968
   __TEXT_EXEC.__exc: 0x2000
   __LAST.__pinst: 0xc
   __DATA.__data: 0xf

   __DATA.__bss: 0x5fa8
   __DATA.__common: 0xb488
   __BOOTDATA.__data: 0x18000
-  Functions: 390
+  Functions: 388
   Symbols:   1
-  CStrings:  2480
+  CStrings:  2473
 
CStrings:
+ "%s: dart %p (%s:%u): SID %u leaf page table flags present in level %hhu page table entry %#zx: 0x%016llx"
+ "SPTM-820.40.24|2026-10-03:14:50:35.671934|"
- "%s(%s:%d) - papt_start(%#llx), num_mappings(%u), flags(%#x)\n"
- "%s: (range %s): no primary range found for requested alias at phys %p, size %u"
- "%s: (range %s): reserved VA range must not have a physical address"
- "SPTM-820.60.12|2026-10-24:01:08:56.464194|"
- "SPTM_FUNCTIONID_REMAP_REGION_RNX"
- "sptm_prepare_region_for_remapping"
- "sptm_remap_region_rnx"
- "target_papt.num_mappings"
- "target_papt.start"
```
