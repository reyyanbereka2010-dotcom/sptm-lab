## DesktopServicesHelper

> `/System/Library/PrivateFrameworks/DesktopServicesPriv.framework/DesktopServicesHelper`

### Sections with Same Size but Changed Content

- `__TEXT.__init_offsets`
- `__TEXT.__objc_methlist`
- `__TEXT.__cstring`
- `__DATA_CONST.__const`
- `__DATA_CONST.__cfstring`
- `__DATA_CONST.__objc_classlist`
- `__DATA_CONST.__objc_catlist`
- `__DATA_CONST.__objc_protolist`
- `__DATA_CONST.__objc_protorefs`
- `__DATA_CONST.__objc_superrefs`
- `__DATA_CONST.__objc_intobj`
- `__DATA_CONST.__objc_arraydata`
- `__DATA_CONST.__objc_arrayobj`
- `__DATA.__objc_const`
- `__DATA.__objc_data`

```diff

-1857.0.0.0.0
-  __TEXT.__text: 0x82db0
+1857.1.8.0.0
+  __TEXT.__text: 0x844dc
   __TEXT.__auth_stubs: 0x1910
-  __TEXT.__objc_stubs: 0x1ea0
+  __TEXT.__objc_stubs: 0x1f00
   __TEXT.__init_offsets: 0x8
   __TEXT.__objc_methlist: 0x924
-  __TEXT.__gcc_except_tab: 0xa77c
+  __TEXT.__gcc_except_tab: 0xaa04
   __TEXT.__const: 0x3460
-  __TEXT.__objc_methname: 0x1e19
+  __TEXT.__objc_methname: 0x1e46
   __TEXT.__objc_classname: 0x14c
   __TEXT.__cstring: 0x27bc
   __TEXT.__objc_methtype: 0x1456
-  __TEXT.__oslogstring: 0x3903
+  __TEXT.__oslogstring: 0x3a11
   __TEXT.__ustring: 0x1a
-  __TEXT.__info_plist: 0x6f5
-  __TEXT.__unwind_info: 0x39b0
+  __TEXT.__info_plist: 0x6f9
+  __TEXT.__unwind_info: 0x3a50
   __DATA_CONST.__const: 0x2bd0
   __DATA_CONST.__cfstring: 0x1440
   __DATA_CONST.__objc_classlist: 0x50

   __DATA_CONST.__objc_arraydata: 0x48
   __DATA_CONST.__objc_arrayobj: 0x18
   __DATA_CONST.__auth_got: 0xc98
-  __DATA_CONST.__got: 0x510
+  __DATA_CONST.__got: 0x518
   __DATA.__objc_const: 0xfe0
-  __DATA.__objc_selrefs: 0x9a8
+  __DATA.__objc_selrefs: 0x9b8
   __DATA.__objc_ivar: 0x8c
   __DATA.__objc_data: 0x320
-  __DATA.__data: 0x519
+  __DATA.__data: 0x5a1
   __DATA.__bss: 0x948
   __DATA.__common: 0x1b0
   - /System/Library/Frameworks/CoreFoundation.framework/CoreFoundation

   - /System/Library/PrivateFrameworks/APFS.framework/APFS
   - /System/Library/PrivateFrameworks/CoreAnalytics.framework/CoreAnalytics
   - /System/Library/PrivateFrameworks/IconServices.framework/IconServices
+  - /System/Library/PrivateFrameworks/TCC.framework/TCC
   - /usr/lib/libSystem.B.dylib
   - /usr/lib/libbsm.0.dylib
   - /usr/lib/libc++.1.dylib
   - /usr/lib/libobjc.A.dylib
-  Functions: 2228
-  Symbols:   578
-  CStrings:  1231
+  Functions: 2253
+  Symbols:   579
+  CStrings:  1237
 
Symbols:
+ _CFURLIsFileReferenceURL
+ _NSFileProviderInternalErrorDomain
+ _objc_autorelease
- __CFURLAttachSecurityScopeToFileURL
- __CFURLCopySecurityScopeFromFileURL
CStrings:
+ "2!0"
+ "Lookup of '%{public}@' needed FP's cache, but nothing is monitoring the provider list"
+ "Move operation path cache is full, evicting an entry"
+ "Unwinding after error - %{public}@"
+ "_URLByInsertingResolveFlags:"
+ "lowercaseString"
+ "rename refused a symlinked component on a resolved path\n\t old: `%{public}@`\n\t new: `%{public}@`"
- "2 0"
```
