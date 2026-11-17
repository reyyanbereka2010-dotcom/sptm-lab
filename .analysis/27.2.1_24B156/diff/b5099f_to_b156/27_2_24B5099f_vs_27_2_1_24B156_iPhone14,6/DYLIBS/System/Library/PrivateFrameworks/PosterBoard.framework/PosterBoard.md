## PosterBoard

> `/System/Library/PrivateFrameworks/PosterBoard.framework/PosterBoard`

```diff

-355.2.10.100.0
-  __TEXT.__text: 0x278034
-  __TEXT.__objc_methlist: 0xf02c
+355.2.12.101.0
+  __TEXT.__text: 0x279794
+  __TEXT.__objc_methlist: 0xf05c
   __TEXT.__const: 0x7334
   __TEXT.__gcc_except_tab: 0x4cc0
-  __TEXT.__cstring: 0x14795
-  __TEXT.__oslogstring: 0x1efaa
+  __TEXT.__cstring: 0x147c5
+  __TEXT.__oslogstring: 0x1f2ca
   __TEXT.__dlopen_cstrs: 0x2c6
   __TEXT.__ustring: 0xe
   __TEXT.__swift5_typeref: 0x894e

   __TEXT.__swift_as_ret: 0x34
   __TEXT.__swift_as_cont: 0xe0
   __TEXT.__swift5_mpenum: 0x8
-  __TEXT.__unwind_info: 0x6d78
+  __TEXT.__unwind_info: 0x6db8
   __TEXT.__eh_frame: 0x1a48
   __TEXT.__objc_stubs: 0x0
   __TEXT.__auth_stubs: 0x0

   __DATA_CONST.__objc_catlist: 0xf0
   __DATA_CONST.__objc_protolist: 0x6d0
   __DATA_CONST.__objc_imageinfo: 0x8
-  __DATA_CONST.__objc_selrefs: 0x9d48
+  __DATA_CONST.__objc_selrefs: 0x9d78
   __DATA_CONST.__objc_protorefs: 0x2d0
   __DATA_CONST.__objc_superrefs: 0x3e8
-  __DATA_CONST.__objc_arraydata: 0x160
-  __DATA_CONST.__got: 0x1dc0
+  __DATA_CONST.__objc_arraydata: 0x178
+  __DATA_CONST.__got: 0x1dd0
   __AUTH_CONST.__const: 0x97b0
-  __AUTH_CONST.__cfstring: 0xc4e0
-  __AUTH_CONST.__objc_const: 0x3e3e8
-  __AUTH_CONST.__objc_arrayobj: 0xc0
+  __AUTH_CONST.__cfstring: 0xc500
+  __AUTH_CONST.__objc_const: 0x3e3f8
+  __AUTH_CONST.__objc_arrayobj: 0xd8
   __AUTH_CONST.__objc_doubleobj: 0x20
   __AUTH_CONST.__objc_intobj: 0xa8
   __AUTH_CONST.__objc_dictobj: 0xa0

   __AUTH.__objc_data: 0x3a38
   __AUTH.__data: 0xfe0
   __DATA.__objc_ivar: 0x10a0
-  __DATA.__data: 0x6340
+  __DATA.__data: 0x6460
   __DATA.__bss: 0x2e20
   __DATA.__common: 0x130
   __DATA_DIRTY.__objc_data: 0x7030

   - /usr/lib/swift/libswift_Concurrency.dylib
   - /usr/lib/swift/libswiftos.dylib
   - /usr/lib/swift/libswiftsimd.dylib
-  Functions: 10974
-  Symbols:   11137
-  CStrings:  4026
+  Functions: 11000
+  Symbols:   11142
+  CStrings:  4035
 
Symbols:
+ +[NSUserDefaults(PBFUtilities) pbf_ambientRepairHasOccurred]
+ +[NSUserDefaults(PBFUtilities) pbf_setAmbientRepairHasOccurred:]
+ -[PBFAmbientRoleCoordinator _ambientPublishedDescriptorsForLegacyDominoProvider:]
+ -[PBFAmbientRoleCoordinator _restoreMissingLegacyDominoAmbientPostersWithChangeHandler:outEvents:]
+ GCC_except_table118
+ ___81-[PBFAmbientRoleCoordinator _ambientPublishedDescriptorsForLegacyDominoProvider:]_block_invoke
- GCC_except_table116
CStrings:
+ "AmbientStandByDowngradeRepairHasOccurred"
+ "[%{public}@] All legacy Domino posters confirmed present;"
+ "[%{public}@] Corrected editingBehavior on existing Clock poster against live descriptor"
+ "[%{public}@] Failed to build restored legacy Domino poster for provider %{public}@ (descriptor %{public}@): %{public}@"
+ "[%{public}@] Failed to correct editingBehavior on existing Clock poster: %{public}@"
+ "[%{public}@] Failed to reorder ambient posters after restoring legacy Domino posters: %{public}@"
+ "[%{public}@] Failed to restore missing legacy Domino poster for provider %{public}@ (descriptor %{public}@): %{public}@"
+ "[%{public}@] No extension store coordinator yet for legacy Domino provider %{public}@; will retry on a later finalize: %{public}@"
+ "[%{public}@] Restored missing legacy Domino poster for provider %{public}@ (descriptor %{public}@)"
```
