## CMContinuityCaptureHost

> `/System/Library/PrivateFrameworks/CMContinuityCaptureHost.framework/CMContinuityCaptureHost`

```diff

-764.22.14.0.0
-  __TEXT.__text: 0xa0ec4
-  __TEXT.__objc_methlist: 0x4dcc
-  __TEXT.__const: 0x1420
-  __TEXT.__cstring: 0x8b85
-  __TEXT.__oslogstring: 0x8958
-  __TEXT.__gcc_except_tab: 0x2d00
-  __TEXT.__swift5_typeref: 0x947
+764.42.8.0.0
+  __TEXT.__text: 0xa129c
+  __TEXT.__objc_methlist: 0x4dfc
+  __TEXT.__const: 0x1434
+  __TEXT.__cstring: 0x8c15
+  __TEXT.__oslogstring: 0x89c7
+  __TEXT.__gcc_except_tab: 0x2d24
+  __TEXT.__swift5_typeref: 0x94e
   __TEXT.__swift5_capture: 0x688
-  __TEXT.__constg_swiftt: 0x764
+  __TEXT.__constg_swiftt: 0x7a8
   __TEXT.__swift5_reflstr: 0x476
-  __TEXT.__swift5_fieldmd: 0x3d0
-  __TEXT.__swift5_types: 0x34
+  __TEXT.__swift5_fieldmd: 0x3e0
+  __TEXT.__swift5_types: 0x38
   __TEXT.__swift_as_entry: 0x128
   __TEXT.__swift_as_ret: 0x144
   __TEXT.__swift_as_cont: 0x1b8

   __TEXT.__swift5_proto: 0x54
   __TEXT.__swift5_acfuncs: 0x64
   __TEXT.__swift5_builtin: 0x28
-  __TEXT.__unwind_info: 0x27e8
+  __TEXT.__unwind_info: 0x2810
   __TEXT.__eh_frame: 0x2408
   __TEXT.__objc_stubs: 0x0
   __TEXT.__auth_stubs: 0x0
   __TEXT.__objc_classname: 0x0
   __TEXT.__objc_methname: 0x0
   __TEXT.__objc_methtype: 0x0
-  __DATA_CONST.__const: 0x1e58
-  __DATA_CONST.__objc_classlist: 0x1e0
+  __DATA_CONST.__const: 0x1e80
+  __DATA_CONST.__objc_classlist: 0x1e8
   __DATA_CONST.__objc_catlist: 0x8
   __DATA_CONST.__objc_protolist: 0x170
   __DATA_CONST.__objc_imageinfo: 0x8
-  __DATA_CONST.__objc_selrefs: 0x2568
+  __DATA_CONST.__objc_selrefs: 0x2598
   __DATA_CONST.__objc_protorefs: 0x68
   __DATA_CONST.__objc_superrefs: 0x198
   __DATA_CONST.__objc_arraydata: 0x68
   __DATA_CONST.__got: 0x978
   __AUTH_CONST.__const: 0x1610
   __AUTH_CONST.__cfstring: 0x42e0
-  __AUTH_CONST.__objc_const: 0x9630
+  __AUTH_CONST.__objc_const: 0x96e0
   __AUTH_CONST.__objc_intobj: 0x3a8
   __AUTH_CONST.__objc_dictobj: 0x28
   __AUTH_CONST.__objc_doubleobj: 0x40

   __AUTH_CONST.__auth_got: 0x1110
   __AUTH_CONST.__auth_ptr: 0x370
   __AUTH.__objc_data: 0x1a38
-  __AUTH.__data: 0x2c8
-  __DATA.__objc_ivar: 0x7a8
+  __AUTH.__data: 0x360
+  __DATA.__objc_ivar: 0x7ac
   __DATA.__data: 0x1360
   __DATA.__bss: 0xc80
   __DATA.__common: 0xa8

   - /System/Library/Frameworks/CoreMotion.framework/CoreMotion
   - /System/Library/Frameworks/CoreServices.framework/CoreServices
   - /System/Library/Frameworks/CoreVideo.framework/CoreVideo
+  - /System/Library/Frameworks/DeveloperToolsSupport.framework/DeveloperToolsSupport
   - /System/Library/Frameworks/Foundation.framework/Foundation
   - /System/Library/Frameworks/IOKit.framework/Versions/A/IOKit
   - /System/Library/Frameworks/IOSurface.framework/IOSurface

   - /usr/lib/swift/libswift_Concurrency.dylib
   - /usr/lib/swift/libswiftos.dylib
   - /usr/lib/swift/libswiftsimd.dylib
-  Functions: 2845
-  Symbols:   4108
-  CStrings:  1621
+  Functions: 2854
+  Symbols:   4121
+  CStrings:  1626
 
Symbols:
+ -[CMContinuityCaptureDiscoverySession _activateDiscoveryClients]
+ -[CMContinuityCaptureDiscoverySession _continuityCaptureEnabledOnMacChangedTo:]
+ -[CMContinuityCaptureDiscoverySession _deactivateDiscoveryClients]
+ -[CMContinuityCaptureDiscoverySession _registerContinuityCaptureEnabledOnMacObserver]
+ GCC_except_table48
+ _FigCaptureProprietaryDefaultsContinuityCaptureEnabledOnMacKey
+ _OBJC_CLASS_$_AVCaptureProprietaryDefaultsSingleton
+ _OBJC_IVAR_$_CMContinuityCaptureDiscoverySession._lastKnownEnabledOnMac
+ __DATA__TtC23CMContinuityCaptureHostP33_404820D67256F8A81E69EC16897E191419ResourceBundleClass
+ __METACLASS_DATA__TtC23CMContinuityCaptureHostP33_404820D67256F8A81E69EC16897E191419ResourceBundleClass
+ ___64-[CMContinuityCaptureDiscoverySession _activateDiscoveryClients]_block_invoke
+ ___79-[CMContinuityCaptureDiscoverySession _continuityCaptureEnabledOnMacChangedTo:]_block_invoke
+ ___85-[CMContinuityCaptureDiscoverySession _registerContinuityCaptureEnabledOnMacObserver]_block_invoke
+ ___block_descriptor_40_e8_32w_e21_v24?0"NSString"816lw32l8
+ _symbolic _____ 23CMContinuityCaptureHost19ResourceBundleClass33_404820D67256F8A81E69EC16897E1914LLC
- GCC_except_table40
- ___47-[CMContinuityCaptureDiscoverySession activate]_block_invoke_2
CStrings:
+ "%@ %s rpCompanionclient re-setup failed"
+ "%@ %s, skipping because Continuity Camera is disabled on the host side"
+ "-[CMContinuityCaptureDiscoverySession _activateDiscoveryClients]"
+ "-[CMContinuityCaptureDiscoverySession activate]_block_invoke"
+ "v24@?0@\"NSString\"8@16"
```
