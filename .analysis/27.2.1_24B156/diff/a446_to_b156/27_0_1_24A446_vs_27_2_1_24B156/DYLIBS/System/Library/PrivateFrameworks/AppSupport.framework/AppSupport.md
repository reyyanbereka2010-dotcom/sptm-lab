## AppSupport

> `/System/Library/PrivateFrameworks/AppSupport.framework/AppSupport`

```diff

-2672.0.0.0.0
-  __TEXT.__text: 0x2de74
+2672.1.5.0.0
+  __TEXT.__text: 0x2e038
   __TEXT.__objc_methlist: 0x12d0
   __TEXT.__cstring: 0x527c
   __TEXT.__const: 0x4dd0

   __AUTH_CONST.__cfstring: 0x3dc0
   __AUTH_CONST.__objc_const: 0x2940
   __AUTH_CONST.__objc_arrayobj: 0x30
-  __AUTH_CONST.__auth_got: 0x10a0
+  __AUTH_CONST.__auth_got: 0x10a8
   __AUTH_CONST.__auth_ptr: 0x0
   __AUTH.__objc_data: 0x690
   __AUTH.__data: 0x38
   __DATA.__objc_ivar: 0x25c
-  __DATA.__data: 0x551
-  __DATA.__bss: 0x248
+  __DATA.__data: 0x591
+  __DATA.__bss: 0x258
   __DATA_DIRTY.__objc_data: 0x280
   __DATA_DIRTY.__data: 0x149
   __DATA_DIRTY.__bss: 0x170

   - /usr/lib/libsqlite3.dylib
   - /usr/lib/libz.1.dylib
   Functions: 1194
-  Symbols:   2471
+  Symbols:   2474
   CStrings:  787
 
Symbols:
+ ___yieldRegisteredDatabases
+ ___yieldStateLock
+ _sleep
Functions:
~ _CPSqliteDatabaseClose : 120 -> 180
~ _CPSqliteRegisterYieldNotifyBlock : 100 -> 140
~ _CPSqliteDatabaseSetShouldYieldWhenRequested : 280 -> 492
~ ___updateNotifyRegistration_block_invoke : 64 -> 204
```
