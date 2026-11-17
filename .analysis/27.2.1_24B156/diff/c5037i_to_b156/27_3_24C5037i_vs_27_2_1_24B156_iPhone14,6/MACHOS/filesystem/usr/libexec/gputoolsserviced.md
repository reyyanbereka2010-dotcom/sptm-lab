## gputoolsserviced

> `/usr/libexec/gputoolsserviced`

### Sections with Same Size but Changed Content

- `__TEXT.__objc_methlist`
- `__TEXT.__const`
- `__TEXT.__cstring`
- `__TEXT.__unwind_info`
- `__DATA_CONST.__const`
- `__DATA_CONST.__cfstring`
- `__DATA_CONST.__objc_intobj`
- `__DATA_CONST.__got`
- `__DATA.__objc_const`
- `__DATA.__objc_selrefs`
- `__DATA.__objc_data`
- `__DATA.__data`

```diff

-2027.2.4.0.0
-  __TEXT.__text: 0x335c8
-  __TEXT.__auth_stubs: 0xf40
+2027.1.3.0.0
+  __TEXT.__text: 0x33584
+  __TEXT.__auth_stubs: 0xf20
   __TEXT.__objc_stubs: 0x5680
   __TEXT.__objc_methlist: 0x363c
   __TEXT.__const: 0x4d0

   __TEXT.__objc_methname: 0x7829
   __TEXT.__objc_classname: 0x84d
   __TEXT.__objc_methtype: 0x1404
-  __TEXT.__info_plist: 0x40b
+  __TEXT.__info_plist: 0x401
   __TEXT.__unwind_info: 0xa30
   __DATA_CONST.__const: 0xba8
   __DATA_CONST.__cfstring: 0x3400

   __DATA_CONST.__objc_arraydata: 0x30
   __DATA_CONST.__objc_dictobj: 0x28
   __DATA_CONST.__objc_arrayobj: 0x18
-  __DATA_CONST.__auth_got: 0x7a8
+  __DATA_CONST.__auth_got: 0x798
   __DATA_CONST.__got: 0x288
   __DATA.__objc_const: 0x6f00
   __DATA.__objc_selrefs: 0x1de8

   - /usr/lib/libobjc.A.dylib
   - /usr/lib/libsqlite3.dylib
   Functions: 1180
-  Symbols:   330
+  Symbols:   328
   CStrings:  2100
 
Symbols:
- _IOObjectRelease
- _IOServiceClose
Functions:
~ sub_100009328 : 10648 -> 10620
~ sub_10000c850 -> sub_10000c834 : 6500 -> 6484
~ sub_10000e41c -> sub_10000e3f0 : 72 -> 48
CStrings:
+ "/Library/Caches/com.apple.xbs/<UUID>/TemporaryDirectory.<TMP>/Sources/GPUToolsDevice/GPUTools/GTMTLCapture/capabilities/runtime/GTCapabilitiesRuntime.m:313"
- "/Library/Caches/com.apple.xbs/<UUID>/TemporaryDirectory.<TMP>/Sources/GPUToolsDevice/GPUTools/GTMTLCapture/capabilities/runtime/GTCapabilitiesRuntime.m:315"
```
