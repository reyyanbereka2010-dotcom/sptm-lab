## nearbyd

> `/usr/libexec/nearbyd`

### Sections with Same Size but Changed Content

- `__TEXT.__init_offsets`
- `__TEXT.__swift5_typeref`
- `__TEXT.__constg_swiftt`
- `__TEXT.__swift5_proto`
- `__TEXT.__swift_as_entry`
- `__TEXT.__swift_as_ret`
- `__TEXT.__swift_as_cont`
- `__TEXT.__eh_frame`
- `__DATA_CONST.__objc_classlist`
- `__DATA_CONST.__objc_catlist`
- `__DATA_CONST.__objc_protolist`
- `__DATA_CONST.__objc_protorefs`
- `__DATA_CONST.__objc_superrefs`
- `__DATA_CONST.__objc_arraydata`
- `__DATA_CONST.__objc_arrayobj`
- `__DATA_CONST.__objc_dictobj`
- `__DATA_CONST.__auth_ptr`
- `__DATA.__objc_data`
- `__DATA.__data`

```diff

-569.0.0.0.0
-  __TEXT.__text: 0x55aab0
-  __TEXT.__auth_stubs: 0x30d0
-  __TEXT.__objc_stubs: 0x17500
+575.0.8.0.0
+  __TEXT.__text: 0x55d9c4
+  __TEXT.__auth_stubs: 0x30f0
+  __TEXT.__objc_stubs: 0x17640
   __TEXT.__init_offsets: 0x6fc
-  __TEXT.__objc_methlist: 0xf85c
-  __TEXT.__gcc_except_tab: 0x55600
-  __TEXT.__const: 0x3fa9b0
-  __TEXT.__cstring: 0x38c82
-  __TEXT.__objc_methname: 0x23925
-  __TEXT.__oslogstring: 0x63a1a
+  __TEXT.__objc_methlist: 0xf8e4
+  __TEXT.__gcc_except_tab: 0x55978
+  __TEXT.__const: 0x3faab0
+  __TEXT.__cstring: 0x38eb2
+  __TEXT.__objc_methname: 0x23b25
+  __TEXT.__oslogstring: 0x63c3a
   __TEXT.__objc_classname: 0x20be
-  __TEXT.__objc_methtype: 0x22ded
+  __TEXT.__objc_methtype: 0x22e0d
   __TEXT.__ustring: 0x60
   __TEXT.__swift5_typeref: 0x7ec
   __TEXT.__swift5_capture: 0x574

   __TEXT.__swift_as_entry: 0x60
   __TEXT.__swift_as_ret: 0x2c
   __TEXT.__swift_as_cont: 0x80
-  __TEXT.__info_plist: 0x40e
-  __TEXT.__unwind_info: 0x1d068
+  __TEXT.__info_plist: 0x412
+  __TEXT.__unwind_info: 0x1d150
   __TEXT.__eh_frame: 0x5a0
-  __DATA_CONST.__const: 0x1f4b8
-  __DATA_CONST.__cfstring: 0x17520
+  __DATA_CONST.__const: 0x1f5c0
+  __DATA_CONST.__cfstring: 0x17800
   __DATA_CONST.__objc_classlist: 0x640
   __DATA_CONST.__objc_catlist: 0x20
   __DATA_CONST.__objc_protolist: 0x330

   __DATA_CONST.__objc_superrefs: 0x538
   __DATA_CONST.__objc_arraydata: 0x480
   __DATA_CONST.__objc_arrayobj: 0x228
-  __DATA_CONST.__objc_intobj: 0x990
+  __DATA_CONST.__objc_intobj: 0x978
   __DATA_CONST.__objc_dictobj: 0xa0
-  __DATA_CONST.__auth_got: 0x1880
-  __DATA_CONST.__got: 0xe60
+  __DATA_CONST.__auth_got: 0x1890
+  __DATA_CONST.__got: 0xe68
   __DATA_CONST.__auth_ptr: 0x300
-  __DATA.__objc_const: 0x1b800
-  __DATA.__objc_selrefs: 0x7180
-  __DATA.__objc_ivar: 0x1a1c
+  __DATA.__objc_const: 0x1b940
+  __DATA.__objc_selrefs: 0x71d0
+  __DATA.__objc_ivar: 0x1a3c
   __DATA.__objc_data: 0x4a18
   __DATA.__data: 0x42cc
-  __DATA.__bss: 0xe6b0
+  __DATA.__bss: 0xe6c0
   __DATA.__common: 0xe80
   - /System/Library/Frameworks/AVFAudio.framework/AVFAudio
   - /System/Library/Frameworks/AVFoundation.framework/AVFoundation

   - /usr/lib/swift/libswift_Concurrency.dylib
   - /usr/lib/swift/libswiftos.dylib
   - /usr/lib/swift/libswiftsimd.dylib
-  Functions: 23573
-  Symbols:   1309
+  Functions: 23619
+  Symbols:   1312
   CStrings:  0
 
Symbols:
+ _CFPreferencesCopyValue
+ _NSSelectorFromString
+ _kCFPreferencesAnyHost
+ _kCFPreferencesCurrentUser
- _CBConnectPeripheralOptionConnectionUseCase
```
