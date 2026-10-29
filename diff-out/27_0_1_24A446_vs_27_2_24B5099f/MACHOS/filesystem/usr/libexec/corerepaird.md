## corerepaird

> `/usr/libexec/corerepaird`

### Sections with Same Size but Changed Content

- `__DATA_CONST.__objc_protorefs`

```diff

-1307.2.4.0.0
-  __TEXT.__text: 0x91b4
-  __TEXT.__auth_stubs: 0x350
-  __TEXT.__objc_stubs: 0x1240
-  __TEXT.__objc_methlist: 0xb1c
-  __TEXT.__const: 0x78
-  __TEXT.__objc_methname: 0x14ff
-  __TEXT.__cstring: 0xb2e
-  __TEXT.__oslogstring: 0x537
-  __TEXT.__objc_classname: 0x232
-  __TEXT.__objc_methtype: 0x5db
-  __TEXT.__gcc_except_tab: 0x58
-  __TEXT.__unwind_info: 0x1d8
-  __DATA_CONST.__const: 0xb8
-  __DATA_CONST.__cfstring: 0xdc0
-  __DATA_CONST.__objc_classlist: 0xe0
-  __DATA_CONST.__objc_protolist: 0x48
+1307.40.64.0.0
+  __TEXT.__text: 0x127c
+  __TEXT.__auth_stubs: 0x1b0
+  __TEXT.__objc_stubs: 0x380
+  __TEXT.__objc_methlist: 0x3d4
+  __TEXT.__const: 0x50
+  __TEXT.__objc_methname: 0x7e9
+  __TEXT.__cstring: 0x1ed
+  __TEXT.__objc_classname: 0xdc
+  __TEXT.__objc_methtype: 0x3e0
+  __TEXT.__oslogstring: 0x1dd
+  __TEXT.__unwind_info: 0xa0
+  __DATA_CONST.__const: 0x40
+  __DATA_CONST.__cfstring: 0x120
+  __DATA_CONST.__objc_classlist: 0x28
+  __DATA_CONST.__objc_protolist: 0x30
   __DATA_CONST.__objc_imageinfo: 0x8
   __DATA_CONST.__objc_protorefs: 0x18
-  __DATA_CONST.__objc_superrefs: 0xc8
-  __DATA_CONST.__objc_intobj: 0x390
-  __DATA_CONST.__objc_arraydata: 0x50
-  __DATA_CONST.__objc_arrayobj: 0x48
-  __DATA_CONST.__objc_doubleobj: 0x20
-  __DATA_CONST.__auth_got: 0x1b8
-  __DATA_CONST.__got: 0x128
-  __DATA.__objc_const: 0x1910
-  __DATA.__objc_selrefs: 0x630
-  __DATA.__objc_ivar: 0x74
-  __DATA.__objc_data: 0x8c0
-  __DATA.__data: 0x388
+  __DATA_CONST.__objc_superrefs: 0x10
+  __DATA_CONST.__auth_got: 0xe0
+  __DATA_CONST.__got: 0x88
+  __DATA.__objc_const: 0x7f0
+  __DATA.__objc_selrefs: 0x288
+  __DATA.__objc_ivar: 0x30
+  __DATA.__objc_data: 0x190
+  __DATA.__data: 0x268
   __DATA.__bss: 0x10
   - /System/Library/Frameworks/CFNetwork.framework/CFNetwork
   - /System/Library/Frameworks/CoreFoundation.framework/CoreFoundation

   - /usr/lib/libz.1.dylib
   - /usr/lib/updaters/libSavageRestoreInfo_iOS.dylib
   - /usr/lib/updaters/libSavageUpdater_iOS.dylib
-  Functions: 180
-  Symbols:   102
+  Functions: 41
+  Symbols:   53
   CStrings:  0
 
Symbols:
- _MGGetBoolAnswer
- _MGGetProductType
- _OBJC_CLASS_$_ASTInstructionalPrompt
- _OBJC_CLASS_$_ASTRepairSessionProvider
- _OBJC_CLASS_$_ASTSuite
- _OBJC_CLASS_$_ASTSuiteResult
- _OBJC_CLASS_$_ASTTestResult
- _OBJC_CLASS_$_CBSUtilities
- _OBJC_CLASS_$_CRDeviceMap
- _OBJC_CLASS_$_CRFDRDeviceController
- _OBJC_CLASS_$_CRFDRUtils
- _OBJC_CLASS_$_CRLocalization
- _OBJC_CLASS_$_CRMesaController
- _OBJC_CLASS_$_CRRepairHistory
- _OBJC_CLASS_$_CRUserDefaults
- _OBJC_CLASS_$_NSCharacterSet
- _OBJC_CLASS_$_NSConstantArray
- _OBJC_CLASS_$_NSConstantDoubleNumber
- _OBJC_CLASS_$_NSConstantIntegerNumber
- _OBJC_CLASS_$_NSMutableDictionary
- __Block_object_dispose
- __NSConcreteStackBlock
- __Unwind_Resume
- ___kCFBooleanTrue
- ___objc_personality_v0
- ___stack_chk_fail
- ___stack_chk_guard
- __dispatch_queue_attr_concurrent
- __os_log_error_impl
- _dispatch_async
- _dispatch_queue_create
- _dispatch_semaphore_create
- _dispatch_semaphore_signal
- _dispatch_semaphore_wait
- _objc_enumerationMutation
- _objc_opt_respondsToSelector
- _objc_release
- _objc_release_x27
- _objc_release_x28
- _objc_release_x9
- _objc_retain
- _objc_retain_x2
- _objc_retain_x20
- _objc_retain_x21
- _objc_retain_x22
- _objc_retain_x8
- _os_transaction_create
- _os_variant_has_internal_content
- _sleep
```
