## AppleNeuralEngine

> `/System/Library/PrivateFrameworks/AppleNeuralEngine.framework/AppleNeuralEngine`

```diff

-382.15.1.0.0
-  __TEXT.__text: 0x59670
-  __TEXT.__objc_methlist: 0x2c3c
+382.101.2.0.0
+  __TEXT.__text: 0x59e8c
+  __TEXT.__objc_methlist: 0x2c54
   __TEXT.__const: 0x2b8
-  __TEXT.__oslogstring: 0xba7b
-  __TEXT.__cstring: 0x3a7f
-  __TEXT.__gcc_except_tab: 0x6b7c
+  __TEXT.__oslogstring: 0xbbd6
+  __TEXT.__cstring: 0x3a9c
+  __TEXT.__gcc_except_tab: 0x6bf0
   __TEXT.__ustring: 0xb76
-  __TEXT.__unwind_info: 0x1620
+  __TEXT.__unwind_info: 0x1640
   __TEXT.__objc_stubs: 0x0
   __TEXT.__auth_stubs: 0x0
   __TEXT.__objc_classname: 0x0

   __DATA_CONST.__objc_protolist: 0x28
   __DATA_CONST.__objc_imageinfo: 0x8
   __DATA_CONST.__weak_got: 0x10
-  __DATA_CONST.__objc_selrefs: 0x1a88
+  __DATA_CONST.__objc_selrefs: 0x1ab0
   __DATA_CONST.__objc_protorefs: 0x10
   __DATA_CONST.__objc_superrefs: 0xd8
   __DATA_CONST.__objc_arraydata: 0x128
-  __DATA_CONST.__got: 0x2f8
-  __AUTH_CONST.__const: 0x4f0
-  __AUTH_CONST.__cfstring: 0x5060
+  __DATA_CONST.__got: 0x300
+  __AUTH_CONST.__const: 0x510
+  __AUTH_CONST.__cfstring: 0x5080
   __AUTH_CONST.__objc_const: 0x3d88
   __AUTH_CONST.__weak_auth_got: 0x28
   __AUTH_CONST.__objc_dictobj: 0x50
   __AUTH_CONST.__objc_intobj: 0x30
   __AUTH_CONST.__objc_arrayobj: 0x78
-  __AUTH_CONST.__auth_got: 0x688
+  __AUTH_CONST.__auth_got: 0x698
   __AUTH_CONST.__auth_ptr: 0x0
-  __AUTH.__objc_data: 0x500
+  __AUTH.__objc_data: 0x190
   __DATA.__objc_ivar: 0x23c
-  __DATA.__data: 0x720
-  __DATA.__bss: 0x190
-  __DATA_DIRTY.__objc_data: 0x730
+  __DATA.__data: 0x728
+  __DATA.__bss: 0x1b0
+  __DATA_DIRTY.__objc_data: 0xaa0
   __DATA_DIRTY.__data: 0x10
   __DATA_DIRTY.__bss: 0xf8
   - /System/Library/Frameworks/CoreFoundation.framework/CoreFoundation

   - /usr/lib/libcompression.dylib
   - /usr/lib/libobjc.A.dylib
   - /usr/lib/libsandbox.1.dylib
-  Functions: 1751
-  Symbols:   2289
-  CStrings:  1487
+  Functions: 1755
+  Symbols:   2301
+  CStrings:  1493
 
Symbols:
+ +[_ANECloneHelper cloneIfWritable:isEncryptedModel:cloneDirectory:useClone:]
+ +[_ANEVirtualClient assetTransferLockForUUID:]
+ -[_ANEVirtualClient transferAssetsToHostAtPathUnlocked:withUUID:modelType:]
+ GCC_except_table102
+ GCC_except_table103
+ GCC_except_table104
+ GCC_except_table112
+ GCC_except_table113
+ GCC_except_table121
+ GCC_except_table138
+ GCC_except_table140
+ GCC_except_table142
+ GCC_except_table157
+ GCC_except_table161
+ GCC_except_table162
+ GCC_except_table167
+ GCC_except_table174
+ GCC_except_table178
+ GCC_except_table179
+ GCC_except_table180
+ GCC_except_table188
+ GCC_except_table46
+ GCC_except_table50
+ GCC_except_table54
+ GCC_except_table63
+ GCC_except_table64
+ GCC_except_table72
+ GCC_except_table73
+ GCC_except_table77
+ GCC_except_table78
+ GCC_except_table86
+ GCC_except_table87
+ GCC_except_table88
+ GCC_except_table97
+ GCC_except_table98
+ _OBJC_CLASS_$_NSLock
+ __ZZ46+[_ANEVirtualClient assetTransferLockForUUID:]E10locksGuard
+ __ZZ46+[_ANEVirtualClient assetTransferLockForUUID:]E5locks
+ __ZZ46+[_ANEVirtualClient assetTransferLockForUUID:]E9onceToken
+ ___46+[_ANEVirtualClient assetTransferLockForUUID:]_block_invoke
+ ___75-[_ANEVirtualClient transferAssetsToHostAtPathUnlocked:withUUID:modelType:]_block_invoke
+ ___75-[_ANEVirtualClient transferAssetsToHostAtPathUnlocked:withUUID:modelType:]_block_invoke_2
+ _cloneIfWritable:isEncryptedModel:cloneDirectory:useClone:.s_tb
+ _kANEFModelMutableClusterIndexKey
+ _mach_timebase_info
+ _proc_pid_rusage
- +[_ANECloneHelper cloneIfWritable:isEncryptedModel:cloneDirectory:]
- GCC_except_table100
- GCC_except_table101
- GCC_except_table106
- GCC_except_table107
- GCC_except_table115
- GCC_except_table116
- GCC_except_table117
- GCC_except_table124
- GCC_except_table145
- GCC_except_table146
- GCC_except_table147
- GCC_except_table164
- GCC_except_table171
- GCC_except_table175
- GCC_except_table176
- GCC_except_table177
- GCC_except_table185
- GCC_except_table47
- GCC_except_table49
- GCC_except_table53
- GCC_except_table55
- GCC_except_table69
- GCC_except_table70
- GCC_except_table74
- GCC_except_table75
- GCC_except_table79
- GCC_except_table80
- GCC_except_table81
- GCC_except_table94
- GCC_except_table95
- GCC_except_table99
- ___67-[_ANEVirtualClient transferAssetsToHostAtPath:withUUID:modelType:]_block_invoke
- ___67-[_ANEVirtualClient transferAssetsToHostAtPath:withUUID:modelType:]_block_invoke_2
CStrings:
+ "%@: Created shared IOSurface with ioSID=%u (size=%u) for all file transfers at path=%@"
+ "%@: copyfile DONE useClone=%d flags=0x%x elapsed_ms=%llu bytes_written=%llu src=%s"
+ "%@: createDirectoryAtPath ok=%d elapsed_ms=%llu path=%@"
+ "%@: removeItemAtPath existed=%d ok=%d elapsed_ms=%llu path=%@"
+ "%@: waiting for in-flight transfer of assetTransferUUID=%@"
+ "ANEFModelMutableClusterIndex"
```
