## SpotlightIndex

> `/System/Library/PrivateFrameworks/SpotlightIndex.framework/SpotlightIndex`

```diff

-2465.1.7.0.0
-  __TEXT.__text: 0x483600
+2465.1.9.0.0
+  __TEXT.__text: 0x485704
   __TEXT.__objc_methlist: 0x404
   __TEXT.__const: 0xa56a
-  __TEXT.__cstring: 0x2f4a4
+  __TEXT.__cstring: 0x2f54f
   __TEXT.__gcc_except_tab: 0x29c
-  __TEXT.__oslogstring: 0x1e105
+  __TEXT.__oslogstring: 0x1e59a
   __TEXT.__ustring: 0x2aa
   __TEXT.__dof_mds: 0x29b
-  __TEXT.__unwind_info: 0x5b68
+  __TEXT.__unwind_info: 0x5b90
   __TEXT.__eh_frame: 0x220
   __TEXT.__objc_stubs: 0x0
   __TEXT.__auth_stubs: 0x0
   __TEXT.__objc_classname: 0x0
   __TEXT.__objc_methname: 0x0
   __TEXT.__objc_methtype: 0x0
-  __DATA_CONST.__const: 0x8a58
+  __DATA_CONST.__const: 0x8aa0
   __DATA_CONST.__objc_classlist: 0x20
   __DATA_CONST.__objc_imageinfo: 0x8
   __DATA_CONST.__objc_selrefs: 0x670

   __AUTH_CONST.__objc_intobj: 0x18
   __AUTH_CONST.__objc_dictobj: 0x28
   __AUTH_CONST.__objc_arrayobj: 0x18
-  __AUTH_CONST.__auth_got: 0x1f38
+  __AUTH_CONST.__auth_got: 0x1f40
   __AUTH_CONST.__auth_ptr: 0x0
   __AUTH.__objc_data: 0xa0
   __AUTH.__data: 0x18d8
   __DATA.__objc_ivar: 0x60
   __DATA.__data: 0xe98
-  __DATA.__bss: 0x4010
+  __DATA.__bss: 0x4000
   __DATA_DIRTY.__objc_data: 0xa0
   __DATA_DIRTY.__data: 0x4d8
   __DATA_DIRTY.__bss: 0x9cb8

   - /usr/lib/libicucore.A.dylib
   - /usr/lib/libobjc.A.dylib
   - /usr/lib/libz.1.dylib
-  Functions: 7757
-  Symbols:   10270
-  CStrings:  8085
+  Functions: 7768
+  Symbols:   10286
+  CStrings:  8110
 
Symbols:
+ GCC_except_table3831
+ GCC_except_table3836
+ GCC_except_table5079
+ GCC_except_table5082
+ GCC_except_table6768
+ __sdb_cache_check_fault
+ __tus_check_fault
+ __tus_protect
+ __tus_unprotect
+ __wrcache_arm_slot
+ __wrcache_free_page
+ _arc4random_uniform
+ _db_cache_call_with_entry
+ _db_cache_dealloc
+ _db_cache_protect_entry
+ _db_cache_unprotect_entry
+ _lazySetupMissingOids
+ _s_mprotect_registry
+ _s_mprotect_registry_capacity
+ _s_mprotect_registry_count
+ _s_mprotect_registry_lock
- GCC_except_table3821
- GCC_except_table3826
- GCC_except_table5069
- GCC_except_table5072
- GCC_except_table6757
CStrings:
+ "%s:%d: duplicate oid sweep not deleting - indexMarkDirty failed for %s, oid %lld left in place"
+ "%s:%d: orphan sweep abandoned - indexMarkDirty failed for %s, oid %lld left in place"
+ "%s:%d: orphan sweep skipped - read only index %s, oid %lld left in place"
+ "((((newIndex->coreSpotlight)?({ ((uint8_t *)newIndex->groups)[docId]; }):({ uint32_t __where=(uint32_t)docId; uint32_t __slot = __where/5; uint32_t __shift= (__where-(__slot*5))*6; uint32_t __word = ((uint32_t)(newIndex->groups[__slot])); (__word >> __shift) & 0x3F ; })) & ((((_Bool)(newIndex->coreSpotlight))) ? 0xFF : (~0x20)))) == 0"
+ "2465.1.9"
+ "???"
+ "ARM"
+ "DISARM"
+ "FREE"
+ "NONE"
+ "PROTECT"
+ "SDB cache %p slot %d op[oldest+%d]: %{public}s dbp=%p"
+ "SDB cache %p slot %d: dbp=%p guarded=%d eligible=%d sz=%zu pgnum=0x%x"
+ "TUS kMDSTagUpdateSetPositionInfo guard fault: addr=%p base=%p size=%zu"
+ "TUS kMDSTagUpdateSetPositionTable guard fault: addr=%p base=%p size=%zu"
+ "TUS kMDSTagUpdateSetPostings guard fault: addr=%p base=%p size=%zu"
+ "TUS kMDSTagUpdateSetTerms (dataAllocator) guard fault: addr=%p slab=%p size=%zu"
+ "TUS kMDSTagUpdateSetTerms (termSlab) guard fault: addr=%p slab=%p size=%zu"
+ "UNPROTECT"
+ "Write cache %p: page lost mprotect eligibility after resize (new_ptr=%p, aligned=%d, dbp_sz=%d, page_sz=%zu)"
+ "Write cache %p: slot %d page %p armed for mprotect guard"
+ "Write cache %p: slot %d page %p freed (was guarded, sz=%zu)"
+ "Write cache %p: slot %d page changed from %p to %p after flush — clearing stale mprotect guard"
+ "_Bool processOneCS(SIRef, int64_t, oid_t, CFStringRef, CFStringRef, int, MDPlistObject, MDPlistObject, CFStringRef, size_t, CFAllocatorRef, _Bool, dispatch_group_t, si_syndication_change_s *, Boolean *)"
+ "_CIDeleteByOidsBulk"
+ "_CIDeleteDuplicates"
+ "mprotect failed: ptr=%p sz=%zu prot=%d errno=%d"
+ "mprotect guard fault at %p: could not acquire registry lock"
+ "void _si_delete_attributes_inner(SIRef, oid_t, _Bool, _Bool, _Bool, _Bool, RLEOIDMutableArrayRef, si_syndication_change_s *, uint32_t)"
- "(((newIndex->coreSpotlight?({ ((uint8_t *)newIndex->groups)[docId]; }):({ uint32_t __where=(uint32_t)docId; uint32_t __slot = __where/5; uint32_t __shift= (__where-(__slot*5))*6; uint32_t __word = ((uint32_t)(newIndex->groups[__slot])); (__word >> __shift) & 0x3F ; }))&(~0x20))) == 0"
- "2465.1.7"
- "_Bool processOneCS(SIRef, int64_t, oid_t, CFStringRef, CFStringRef, int, MDPlistObject, MDPlistObject, CFStringRef, size_t, CFAllocatorRef, _Bool, dispatch_group_t, _Bool *, Boolean *)"
- "void _si_delete_attributes_inner(SIRef, oid_t, _Bool, _Bool, _Bool, _Bool, RLEOIDMutableArrayRef, _Bool *, uint32_t)"
```
