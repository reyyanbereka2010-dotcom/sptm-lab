## rapportd

> `/usr/libexec/rapportd`

### Sections with Same Size but Changed Content

- `__TEXT.__swift5_capture`
- `__TEXT.__swift5_assocty`
- `__TEXT.__swift5_builtin`
- `__TEXT.__swift5_fieldmd`
- `__TEXT.__swift5_proto`
- `__TEXT.__swift5_types`
- `__TEXT.__swift_as_entry`
- `__TEXT.__swift_as_ret`
- `__TEXT.__swift_as_cont`
- `__TEXT.__swift5_protos`
- `__TEXT.__swift5_acfuncs`
- `__TEXT.__swift5_mpenum`
- `__TEXT.__eh_frame`
- `__DATA_CONST.__objc_catlist`
- `__DATA_CONST.__objc_intobj`
- `__DATA_CONST.__objc_arraydata`
- `__DATA_CONST.__objc_arrayobj`
- `__DATA_CONST.__objc_dictobj`
- `__DATA_CONST.__auth_ptr`

```diff

-751.100.2.0.0
-  __TEXT.__text: 0x198290
-  __TEXT.__auth_stubs: 0x39f0
-  __TEXT.__objc_stubs: 0x13620
-  __TEXT.__objc_methlist: 0xa0d0
-  __TEXT.__const: 0x6160
-  __TEXT.__cstring: 0x36db6
-  __TEXT.__objc_classname: 0x10bf
-  __TEXT.__objc_methtype: 0x4a81
-  __TEXT.__gcc_except_tab: 0x24b0
-  __TEXT.__objc_methname: 0x1c840
-  __TEXT.__oslogstring: 0x3542
-  __TEXT.__swift5_typeref: 0x1776
+751.200.74.0.0
+  __TEXT.__text: 0x1a6bec
+  __TEXT.__auth_stubs: 0x3a30
+  __TEXT.__objc_stubs: 0x14400
+  __TEXT.__objc_methlist: 0xada8
+  __TEXT.__const: 0x6640
+  __TEXT.__cstring: 0x3d716
+  __TEXT.__objc_classname: 0x11af
+  __TEXT.__objc_methtype: 0x4f81
+  __TEXT.__gcc_except_tab: 0x2550
+  __TEXT.__objc_methname: 0x1e7c0
+  __TEXT.__oslogstring: 0x3662
+  __TEXT.__swift5_typeref: 0x17ca
   __TEXT.__swift5_capture: 0xb78
   __TEXT.__swift5_reflstr: 0xfc4
   __TEXT.__swift5_assocty: 0x190
-  __TEXT.__constg_swiftt: 0xe58
+  __TEXT.__constg_swiftt: 0xe60
   __TEXT.__swift5_builtin: 0x78
   __TEXT.__swift5_fieldmd: 0xf3c
   __TEXT.__swift5_proto: 0x1cc

   __TEXT.__swift5_protos: 0x4
   __TEXT.__swift5_acfuncs: 0x104
   __TEXT.__swift5_mpenum: 0x8
-  __TEXT.__info_plist: 0x59a
-  __TEXT.__unwind_info: 0x5970
+  __TEXT.__info_plist: 0x5a4
+  __TEXT.__unwind_info: 0x5ca8
   __TEXT.__eh_frame: 0x4c44
-  __DATA_CONST.__const: 0x8498
-  __DATA_CONST.__cfstring: 0x6600
-  __DATA_CONST.__objc_classlist: 0x3a0
+  __DATA_CONST.__const: 0x86f8
+  __DATA_CONST.__cfstring: 0xa180
+  __DATA_CONST.__objc_classlist: 0x3d0
   __DATA_CONST.__objc_catlist: 0x10
-  __DATA_CONST.__objc_protolist: 0x178
+  __DATA_CONST.__objc_protolist: 0x1a0
   __DATA_CONST.__objc_imageinfo: 0x8
-  __DATA_CONST.__objc_protorefs: 0xc8
-  __DATA_CONST.__objc_superrefs: 0x228
+  __DATA_CONST.__objc_protorefs: 0xd8
+  __DATA_CONST.__objc_superrefs: 0x250
   __DATA_CONST.__objc_intobj: 0x3d8
   __DATA_CONST.__objc_arraydata: 0x58
   __DATA_CONST.__objc_arrayobj: 0x18
   __DATA_CONST.__objc_dictobj: 0x50
   __DATA_CONST.__objc_doubleobj: 0x20
-  __DATA_CONST.__auth_got: 0x1d08
-  __DATA_CONST.__got: 0xac8
+  __DATA_CONST.__auth_got: 0x1d28
+  __DATA_CONST.__got: 0xad8
   __DATA_CONST.__auth_ptr: 0x670
-  __DATA.__objc_const: 0x11d88
-  __DATA.__objc_selrefs: 0x5e80
-  __DATA.__objc_ivar: 0x113c
-  __DATA.__objc_data: 0x2d88
-  __DATA.__data: 0x3af8
-  __DATA.__bss: 0x4730
+  __DATA.__objc_const: 0x12cb0
+  __DATA.__objc_selrefs: 0x6570
+  __DATA.__objc_ivar: 0x11f8
+  __DATA.__objc_data: 0x2f70
+  __DATA.__data: 0x3e08
+  __DATA.__bss: 0x47f0
   __DATA.__common: 0xd0
   - /System/Library/Frameworks/AVFoundation.framework/AVFoundation
   - /System/Library/Frameworks/CFNetwork.framework/CFNetwork

   - /usr/lib/swift/libswiftCoreMIDI.dylib
   - /usr/lib/swift/libswiftDispatch.dylib
   - /usr/lib/swift/libswiftDistributed.dylib
+  - /usr/lib/swift/libswiftIntents.dylib
   - /usr/lib/swift/libswiftMetal.dylib
   - /usr/lib/swift/libswiftOSLog.dylib
   - /usr/lib/swift/libswiftObjectiveC.dylib

   - /usr/lib/swift/libswift_Concurrency.dylib
   - /usr/lib/swift/libswiftos.dylib
   - /usr/lib/swift/libswiftsimd.dylib
-  Functions: 8599
-  Symbols:   1455
+  Functions: 8975
+  Symbols:   1462
   CStrings:  0
 
Symbols:
+ _$s10Foundation4UUIDV2eeoiySbAC_ACtFZ
+ _$s11Distributed0A23TargetInvocationDecoderP18decodeNextArgumentqd__yKlFTj
+ _OBJC_CLASS_$_NSScanner
+ _OBJC_CLASS_$_RPAccessPolicyClient
+ __os_log_fault_impl
+ __swift_FORCE_LOAD_$_swiftIntents
+ _mach_port_deallocate
+ _nw_parameters_create_from_dictionary
+ _objc_copyWeak
+ _objc_initWeak
- _$s7Network30NWActorSystemInvocationDecoderV18decodeNextArgumentxyKSeRzSERzlF
- _swift_conformsToProtocol2
- _swift_coroFrameAlloc
```
