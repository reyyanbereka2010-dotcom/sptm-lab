## CoreUI

> `/System/Library/PrivateFrameworks/CoreUI.framework/CoreUI`

```diff

-1010.0.0.0.0
-  __TEXT.__text: 0xe6104
+1011.4.0.0.0
+  __TEXT.__text: 0xe6554
   __TEXT.__delay_stubs: 0x40
   __TEXT.__delay_helper: 0xa4
   __TEXT.__objc_methlist: 0xa420
   __TEXT.__const: 0x64d8
-  __TEXT.__gcc_except_tab: 0x2c7c
-  __TEXT.__cstring: 0x25d27
+  __TEXT.__gcc_except_tab: 0x2cac
+  __TEXT.__cstring: 0x26071
   __TEXT.__oslogstring: 0x200
   __TEXT.__constg_swiftt: 0x2fc
   __TEXT.__swift5_typeref: 0x38e

   __TEXT.__swift5_capture: 0x168
   __TEXT.__swift5_proto: 0x20
   __TEXT.__swift5_assocty: 0x58
-  __TEXT.__unwind_info: 0x43d8
+  __TEXT.__unwind_info: 0x43e0
   __TEXT.__eh_frame: 0x120
   __TEXT.__objc_stubs: 0x0
   __TEXT.__auth_stubs: 0x0

   __DATA_CONST.__objc_superrefs: 0x4b0
   __DATA_CONST.__objc_arraydata: 0xbe0
   __DATA_CONST.__got: 0xa48
-  __AUTH_CONST.__const: 0x3660
-  __AUTH_CONST.__cfstring: 0x12540
+  __AUTH_CONST.__const: 0x3680
+  __AUTH_CONST.__cfstring: 0x12580
   __AUTH_CONST.__objc_const: 0xf298
   __AUTH_CONST.__weak_auth_got: 0x28
   __AUTH_CONST.__objc_intobj: 0x300

   __AUTH_CONST.__objc_arrayobj: 0x180
   __AUTH_CONST.__objc_dictobj: 0x50
   __AUTH_CONST.__objc_floatobj: 0x20
-  __AUTH_CONST.__auth_got: 0x17b8
+  __AUTH_CONST.__auth_got: 0x17e0
   __AUTH_CONST.__auth_ptr: 0x148
-  __AUTH.__objc_data: 0x22e0
+  __AUTH.__objc_data: 0x2290
   __AUTH.__data: 0x128
   __DATA.__objc_ivar: 0xc34
   __DATA.__data: 0x79c
   __DATA.__common: 0x8
-  __DATA.__bss: 0x7b8
-  __DATA_DIRTY.__objc_data: 0xff0
+  __DATA.__bss: 0x7d8
+  __DATA_DIRTY.__objc_data: 0x1040
   __DATA_DIRTY.__crash_info: 0x148
   __DATA_DIRTY.__bss: 0x538
   - /System/Library/Frameworks/Accelerate.framework/Accelerate

   - /usr/lib/swift/libswift_Builtin_float.dylib
   - /usr/lib/swift/libswiftos.dylib
   - /usr/lib/swift/libswiftsimd.dylib
-  Functions: 5828
-  Symbols:   9208
-  CStrings:  5504
+  Functions: 5830
+  Symbols:   9218
+  CStrings:  5518
 
Symbols:
+ __ZGVZL15__CSIBVGCLocalevE7localeC
+ __ZZL15__CSIBVGCLocalevE7localeC
+ _____preferredLocalization_block_invoke
+ ___cxa_guard_abort
+ ___cxa_guard_acquire
+ ___cxa_guard_release
+ ___preferredLocalization.__preferredLocalizationCache
+ ___preferredLocalization.__preferredLocalizationOnce
+ _newlocale
+ _snprintf_l
CStrings:
+ "%@:%@"
+ "C"
+ "CoreUI: CSI bitmap data starts past the end of the rendition data"
+ "CoreUI: CSI image index %u (offset %u) is outside the rendition data: '%@'"
+ "CoreUI: Deepmap 2.0 block length %zu is smaller than its header"
+ "CoreUI: Deepmap 2.0 compressedBytes %llu exceeds block length %zu"
+ "CoreUI: Deepmap block length %zu is smaller than its header"
+ "CoreUI: Deepmap compressedBytes %llu exceeds block length %zu"
+ "CoreUI: Invalid chunk rows of %lu in image of height %lu (rows already decoded: %lu)"
+ "CoreUI: raw image slice needs %zu bytes at offset %zu but only %zu bytes of bitmap data are available (rowbytes %zu)"
+ "com.apple.coreui-preferred-localization-cache"
+ "decompressData: %zu byte block too small to hold the row index for rows %d..%d\n"
+ "decompressData: invalid region %d,%d %dx%d\n"
+ "decompressData: row %d offset %u lies outside the %zu byte block\n"
+ "decompressData: truncated scanline %d in the %zu byte block\n"
- "_ReadFreeList: tring to read count of freelist table."
```
