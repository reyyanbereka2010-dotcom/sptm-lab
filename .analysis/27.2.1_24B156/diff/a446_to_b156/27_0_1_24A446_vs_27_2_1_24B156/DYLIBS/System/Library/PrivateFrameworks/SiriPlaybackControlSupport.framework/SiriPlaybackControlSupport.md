## SiriPlaybackControlSupport

> `/System/Library/PrivateFrameworks/SiriPlaybackControlSupport.framework/SiriPlaybackControlSupport`

```diff

-3600.26.17.0.0
-  __TEXT.__text: 0x8371c
+3605.17.1.0.0
+  __TEXT.__text: 0x86160
   __TEXT.__objc_methlist: 0x1a4
-  __TEXT.__const: 0x4bf2
-  __TEXT.__swift5_typeref: 0x1a22
-  __TEXT.__swift5_capture: 0x159c
-  __TEXT.__oslogstring: 0x5fac
-  __TEXT.__swift5_fieldmd: 0x21e0
-  __TEXT.__constg_swiftt: 0x1dc0
+  __TEXT.__const: 0x4ce2
+  __TEXT.__swift5_typeref: 0x1b0c
+  __TEXT.__swift5_capture: 0x15fc
+  __TEXT.__oslogstring: 0x621c
+  __TEXT.__swift5_fieldmd: 0x2240
+  __TEXT.__constg_swiftt: 0x1e4c
   __TEXT.__swift5_builtin: 0x78
-  __TEXT.__swift5_reflstr: 0x1910
+  __TEXT.__swift5_reflstr: 0x1940
   __TEXT.__swift5_assocty: 0x508
   __TEXT.__cstring: 0x2697
-  __TEXT.__swift5_protos: 0x54
-  __TEXT.__swift5_proto: 0x314
-  __TEXT.__swift5_types: 0x180
+  __TEXT.__swift5_protos: 0x5c
+  __TEXT.__swift5_proto: 0x31c
+  __TEXT.__swift5_types: 0x184
   __TEXT.__swift5_mpenum: 0x40
-  __TEXT.__unwind_info: 0x1e88
-  __TEXT.__eh_frame: 0x10f0
+  __TEXT.__unwind_info: 0x1ea8
+  __TEXT.__eh_frame: 0x1110
   __TEXT.__objc_stubs: 0x0
   __TEXT.__auth_stubs: 0x0
   __TEXT.__objc_classname: 0x0

   __DATA_CONST.__objc_classlist: 0x68
   __DATA_CONST.__objc_protolist: 0x40
   __DATA_CONST.__objc_imageinfo: 0x8
-  __DATA_CONST.__objc_selrefs: 0x4a0
+  __DATA_CONST.__objc_selrefs: 0x4c0
   __DATA_CONST.__objc_protorefs: 0x20
   __DATA_CONST.__got: 0x0
-  __AUTH_CONST.__const: 0x80c8
+  __AUTH_CONST.__const: 0x8250
   __AUTH_CONST.__objc_const: 0x1478
-  __AUTH_CONST.__auth_got: 0xf68
-  __AUTH_CONST.__auth_ptr: 0x6c0
+  __AUTH_CONST.__auth_got: 0xf80
+  __AUTH_CONST.__auth_ptr: 0x6d8
   __AUTH.__objc_data: 0x2a8
-  __AUTH.__data: 0x12a8
-  __DATA.__data: 0x1100
+  __AUTH.__data: 0x12b0
+  __DATA.__data: 0x1148
   __DATA.__bss: 0x5a80
   __DATA.__common: 0xd8
   - /System/Library/Frameworks/CoreFoundation.framework/CoreFoundation

   - /usr/lib/swift/libswift_Builtin_float.dylib
   - /usr/lib/swift/libswiftos.dylib
   - /usr/lib/swift/libswiftsimd.dylib
-  Functions: 4288
-  Symbols:   1116
-  CStrings:  691
+  Functions: 4362
+  Symbols:   1137
+  CStrings:  697
 
Symbols:
+ _HMAccessoryCategoryTypeTelevisionSetTopBox
+ _HMAccessoryCategoryTypeTelevisionStreamingStick
+ _NSSelectorFromString
+ _OBJC_CLASS_$_HMMediaGroup
+ ___swift_closure_destructor.247Tm
+ ___swift_closure_destructor.43Tm
+ _kMRMediaRemoteCommandInfoPreferredIntervalsKey
+ _objc_retainAutorelease
+ _objc_retain_x28
+ _symbolic $s26SiriPlaybackControlSupport14AudioGroupTypeP
+ _symbolic $s26SiriPlaybackControlSupport15MediaSystemTypeP
+ _symbolic SDySSypG
+ _symbolic Say_____GIegg_ 26SiriPlaybackControlSupport16SupportedCommandV
+ _symbolic SdSgIegy_
+ _symbolic _____ 26SiriPlaybackControlSupport16SupportedCommandV
+ _symbolic ______p 26SiriPlaybackControlSupport14AudioGroupTypeP
+ _symbolic ______p 26SiriPlaybackControlSupport15MediaSystemTypeP
+ _symbolic ______pSg 26SiriPlaybackControlSupport14AudioGroupTypeP
+ _symbolic ______pSg 26SiriPlaybackControlSupport15MediaSystemTypeP
+ _symbolic _____ySb_____GIegn_ s6ResultOsRi_zRi0_zrlE 26SiriPlaybackControlSupport13LanguageErrorO
+ _symbolic _____y_____G s23_ContiguousArrayStorageC 26SiriPlaybackControlSupport16SupportedCommandV
+ _symbolic _____y______pG s23_ContiguousArrayStorageC 26SiriPlaybackControlSupport14AudioGroupTypeP
+ _symbolic _____y______pG s23_ContiguousArrayStorageC 26SiriPlaybackControlSupport15MediaSystemTypeP
+ _type_layout_string 26SiriPlaybackControlSupport16SupportedCommandV
- ___swift_closure_destructor.257Tm
- ___swift_closure_destructor.37Tm
- _symbolic SbIegn_
CStrings:
+ "Accessory %s is a speaker in surround system %s"
+ "Accessory %s is in no media system and has no audio destination identifier"
+ "Accessory %s matched none of the %ld audio group(s)"
+ "HomeEntityMatchingService#accessories %s has deviceType %{public}s, which the predicate's %{public}s does not ask for, skipping..."
+ "HomeEntityMatchingService#accessories %s has no DeviceCategory for homekitType %{public}s, so it is untargetable by any predicate. Add the type to DeviceCategory.homekitToCategoryMap. Skipping..."
+ "PlaybackControlling#timeSkipFallbackInterval default implementation should not be used"
+ "Track skip unsupported for now playing app, falling back to a %fs time skip"
- "HomeEntityMatchingService#accessories deviceType doesn't match predicate, skipping..."
```
