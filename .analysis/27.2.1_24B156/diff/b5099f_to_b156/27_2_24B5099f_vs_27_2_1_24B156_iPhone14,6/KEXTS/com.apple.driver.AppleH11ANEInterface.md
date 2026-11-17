## com.apple.driver.AppleH11ANEInterface

> `com.apple.driver.AppleH11ANEInterface`

```diff

-10.102.3.0.0
+10.102.4.0.0
   __TEXT.__cstring: 0x119cf
-  __TEXT.__os_log: 0x3c38a
+  __TEXT.__os_log: 0x3c388
   __TEXT.__const: 0x1244
-  __TEXT_EXEC.__text: 0x153b70
-  __TEXT_EXEC.__auth_stubs: 0x10f0
+  __TEXT_EXEC.__text: 0x153bb4
+  __TEXT_EXEC.__auth_stubs: 0x10e0
   __DATA.__data: 0x54f4
   __DATA.__common: 0x7d8
   __DATA.__bss: 0x868

   __DATA_CONST.__const: 0xfe30
   __DATA_CONST.__kalloc_type: 0x7000
   __DATA_CONST.__kalloc_var: 0x8ac0
-  __DATA_CONST.__auth_got: 0x878
+  __DATA_CONST.__auth_got: 0x870
   __DATA_CONST.__got: 0x140
   __DATA_CONST.__auth_ptr: 0x8
   Functions: 5043
Functions:
~ sub_fffffff0089a4970 -> sub_fffffff00899f270 : 240 -> 244
~ sub_fffffff0089a5414 -> sub_fffffff00899fd18 : 1000 -> 1008
~ sub_fffffff0089a57fc -> sub_fffffff0089a0108 : 988 -> 1020
~ sub_fffffff0089a5bd8 -> sub_fffffff0089a0504 : 440 -> 460
~ sub_fffffff0089a66b4 -> sub_fffffff0089a0ff4 : 460 -> 464
CStrings:
+ "%s: %s: read advise vnode: %p fileOffset: %lld fileSize: 0x%llx\n"
+ "[ERROR] %s: %s: vnode read advise failed, ret=%d\n"
- "%s: %s: vnode_rdadvise vnode: %p fileOffset: %lld fileSize: 0x%llx\n"
- "[INFO] %s: %s: vnode read advise failed, ret=%d\n"
```
