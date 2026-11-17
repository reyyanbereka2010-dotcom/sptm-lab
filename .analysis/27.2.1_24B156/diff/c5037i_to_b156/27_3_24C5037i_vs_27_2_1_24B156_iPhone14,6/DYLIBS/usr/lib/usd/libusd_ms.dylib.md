## libusd_ms.dylib

> `/usr/lib/usd/libusd_ms.dylib`

### Sections with Same Size but Changed Content

- `__TEXT.__cstring`

```diff

 24.1.32.0.0
-  __TEXT.__text: 0x2757840
+  __TEXT.__text: 0x27576d4
   __TEXT.__gcc_except_tab: 0x25d4e4
   __TEXT.__const: 0x62cda0
   __TEXT.__cstring: 0x2b244c

   __TEXT.__swift5_protos: 0xb0
   __TEXT.__swift5_types2: 0x1c
   __TEXT.__swift5_capture: 0x18c
-  __TEXT.__unwind_info: 0x112b90
+  __TEXT.__unwind_info: 0x112b80
   __TEXT.__eh_frame: 0x3caf8
   __TEXT.__objc_stubs: 0x0
   __TEXT.__auth_stubs: 0x0

   __AUTH_CONST.__objc_intobj: 0x210
   __AUTH_CONST.__objc_dictobj: 0x28
   __AUTH_CONST.__auth_got: 0x1b28
-  __AUTH_CONST.__auth_ptr: 0x10a8
+  __AUTH_CONST.__auth_ptr: 0xf50
   __AUTH.__data: 0x5f48
   __AUTH.__mtlx_registry: 0x2c0
   __AUTH.pxrctor: 0x40

   - /usr/lib/swift/libswiftObjectiveC.dylib
   - /usr/lib/swift/libswiftXPC.dylib
   - /usr/lib/swift/libswift_Builtin_float.dylib
+  - /usr/lib/swift/libswift_errno.dylib
   - /usr/lib/swift/libswiftos.dylib
-  Functions: 201013
-  Symbols:   54423
+  Functions: 201009
+  Symbols:   54424
   CStrings:  31375
 
Symbols:
+ __swift_FORCE_LOAD_$_swift_errno
CStrings:
+ "17:06:18)"
+ "Oct  3 2026"
- "00:38:35)"
- "Oct 23 2026"
```
