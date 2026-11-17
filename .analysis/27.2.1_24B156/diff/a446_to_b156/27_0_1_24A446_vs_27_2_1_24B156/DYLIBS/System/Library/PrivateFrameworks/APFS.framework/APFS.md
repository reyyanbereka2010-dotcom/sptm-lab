## APFS

> `/System/Library/PrivateFrameworks/APFS.framework/APFS`

```diff

-3288.2.1.0.0
-  __TEXT.__text: 0x543a8
+3288.42.1.0.0
+  __TEXT.__text: 0x54714
   __TEXT.__const: 0x8540
-  __TEXT.__cstring: 0xe85d
+  __TEXT.__cstring: 0xe88c
   __TEXT.__oslogstring: 0x11b8
   __TEXT.__gcc_except_tab: 0x1c
-  __TEXT.__unwind_info: 0x9d8
+  __TEXT.__unwind_info: 0x9e8
   __TEXT.__auth_stubs: 0x0
   __DATA_CONST.__const: 0x558
   __DATA_CONST.__got: 0x0
   __AUTH_CONST.__const: 0x380
-  __AUTH_CONST.__cfstring: 0x1360
+  __AUTH_CONST.__cfstring: 0x13a0
   __AUTH_CONST.__weak_auth_got: 0x8
   __AUTH_CONST.__auth_got: 0x638
   __AUTH_CONST.__auth_ptr: 0x0
-  __AUTH.__data: 0x148
-  __DATA.__data: 0x9c
+  __DATA.__data: 0xc
   __DATA.__bss: 0x40
   __DATA.__common: 0x418
+  __DATA_DIRTY.__data: 0x1d8
   - /System/Library/Frameworks/CoreFoundation.framework/CoreFoundation
   - /System/Library/Frameworks/IOKit.framework/Versions/A/IOKit
   - /usr/lib/libSystem.B.dylib
   - /usr/lib/libc++.1.dylib
   - /usr/lib/libutil.dylib
-  Functions: 901
-  Symbols:   1127
-  CStrings:  1404
+  Functions: 903
+  Symbols:   1129
+  CStrings:  1407
 
Symbols:
+ _btree_node_val_space_total
+ _is_fake_mount_node
CStrings:
+ "3288.42.1"
+ "IOMatchCategory"
+ "btree_node_compact"
+ "mount_apfs"
- "3288.2.1"
```
