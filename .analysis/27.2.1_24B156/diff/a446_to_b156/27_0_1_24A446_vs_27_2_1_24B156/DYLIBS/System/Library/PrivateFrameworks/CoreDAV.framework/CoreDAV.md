## CoreDAV

> `/System/Library/PrivateFrameworks/CoreDAV.framework/CoreDAV`

```diff

-1248.0.0.0.0
-  __TEXT.__text: 0x51eb0
+1248.2.1.0.0
+  __TEXT.__text: 0x51ebc
   __TEXT.__objc_methlist: 0x56f8
   __TEXT.__cstring: 0x3ded
   __TEXT.__const: 0xe0

   __DATA_CONST.__objc_catlist: 0x30
   __DATA_CONST.__objc_protolist: 0xc0
   __DATA_CONST.__objc_imageinfo: 0x8
-  __DATA_CONST.__objc_selrefs: 0x27a8
+  __DATA_CONST.__objc_selrefs: 0x27b0
   __DATA_CONST.__objc_superrefs: 0x358
   __DATA_CONST.__objc_arraydata: 0x18
   __DATA_CONST.__got: 0x498

   __AUTH_CONST.__auth_got: 0x540
   __AUTH_CONST.__auth_ptr: 0x0
   __DATA.__objc_ivar: 0x798
-  __DATA.__data: 0x918
-  __DATA.__bss: 0x80
+  __DATA.__bss: 0x70
   __DATA_DIRTY.__objc_data: 0x22b0
-  __DATA_DIRTY.__data: 0x1
-  __DATA_DIRTY.__bss: 0xa0
+  __DATA_DIRTY.__data: 0x920
+  __DATA_DIRTY.__bss: 0xb0
   - /System/Library/Frameworks/CFNetwork.framework/CFNetwork
   - /System/Library/Frameworks/CoreFoundation.framework/CoreFoundation
   - /System/Library/Frameworks/Foundation.framework/Foundation
Symbols:
+ -[CoreDAVMultiGetWithFallbackTaskGroup _fatalMultiGetError]
- -[CoreDAVMultiGetWithFallbackTaskGroup error]
Functions:
~ ___53-[CoreDAVMultiGetWithFallbackTaskGroup _fetchOneItem]_block_invoke : 536 -> 552
~ ___54-[CoreDAVMultiGetWithFallbackTaskGroup startTaskGroup]_block_invoke : 312 -> 308
```
