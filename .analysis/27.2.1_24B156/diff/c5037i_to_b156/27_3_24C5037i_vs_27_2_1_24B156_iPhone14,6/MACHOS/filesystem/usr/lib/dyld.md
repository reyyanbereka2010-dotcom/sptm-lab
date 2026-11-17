## dyld

> `/usr/lib/dyld`

### Sections with Same Size but Changed Content

- `__AUTH_CONST.__const`
- `__AUTH_CONST.__auth_ptr`
- `__DATA.__data`
- `__DATA_DIRTY.__all_image_info`

```diff

-27200.1.0.0.0
-  __TEXT.__text: 0x9f360
-  __TEXT.__const: 0x19c8
-  __TEXT.__cstring: 0x126a2
-  __TEXT.__info_plist: 0x4ed
-  __TEXT.__unwind_info: 0x35d0
-  __DATA_CONST.__const: 0x5668
+27104.0.0.0.0
+  __TEXT.__text: 0x9ee60
+  __TEXT.__const: 0x1998
+  __TEXT.__cstring: 0x1263d
+  __TEXT.__info_plist: 0x4eb
+  __TEXT.__unwind_info: 0x35b8
+  __DATA_CONST.__const: 0x5618
   __AUTH_CONST.__const: 0x2760
   __AUTH_CONST.__auth_ptr: 0x98
   __DATA.__data: 0x1c0

   __DATA_DIRTY.__bss: 0x1bc0
   __TPRO_CONST.__data: 0xe1
   __TPRO_CONST.__allocator: 0x20000
-  Functions: 3430
-  Symbols:   3675
-  CStrings:  2262
+  Functions: 3423
+  Symbols:   3667
+  CStrings:  2260
 
Symbols:
- _ZN5dyld35ArrayIN5dyld417InterposeTupleAllEE9push_backERKS2_
- __ZN3lsl6VectorIN5dyld417InterposeTupleAllEE9push_backERKS2_
- __ZN5dyld35ArrayIN5dyld417InterposeTupleAllEE9push_backERKS2_
- __ZNK15DyldSharedCache12inTPRORegionEPKv
- __ZNK15DyldSharedCache17forEachTPRORegionEU13block_pointerFvPKvyyRbE
- __ZNK5dyld46Loader6headerERKNS_12RuntimeStateE
- ___ZNK5dyld46Loader29applyFixupsCheckCachePatchingERNS_12RuntimeStateERNS_34DyldCacheDataConstLazyScopedWriterE_block_invoke
- ____ZNK15DyldSharedCache12inTPRORegionEPKv_block_invoke
CStrings:
+ "27104"
+ "@(#)VERSION:Darwin Ignition Sequence Version 1.0.0: Tue Oct 13 20:59:49 PDT 2026; root:libignition-64~29988/libignition_core/RELEASE_ARM64E"
+ "Darwin Ignition Sequence Version 1.0.0: Tue Oct 13 20:59:49 PDT 2026; root:libignition-64~29988/libignition_core/RELEASE_ARM64E"
- "  cache dylib rooted, so also interposed cache binds to 0x%08lX with 0x%08lX\n"
- "27200.1"
- "@(#)VERSION:Darwin Ignition Sequence Version 1.0.0: Sat Oct 24 01:08:15 PDT 2026; root:libignition-64~30250/libignition_core/RELEASE_ARM64E"
- "Darwin Ignition Sequence Version 1.0.0: Sat Oct 24 01:08:15 PDT 2026; root:libignition-64~30250/libignition_core/RELEASE_ARM64E"
- "v40@?0r^v8Q16Q24^B32"
```
