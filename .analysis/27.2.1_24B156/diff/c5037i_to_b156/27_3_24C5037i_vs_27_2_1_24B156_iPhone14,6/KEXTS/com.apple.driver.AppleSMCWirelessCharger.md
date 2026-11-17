## com.apple.driver.AppleSMCWirelessCharger

> `com.apple.driver.AppleSMCWirelessCharger`

```diff

-155.60.4.0.0
+155.40.5.0.0
   __TEXT.__const: 0x8c
-  __TEXT.__cstring: 0x38a0
+  __TEXT.__cstring: 0x3850
   __TEXT.__os_log: 0x5f0
-  __TEXT_EXEC.__text: 0x11758
+  __TEXT_EXEC.__text: 0x11604
   __TEXT_EXEC.__auth_stubs: 0x5e0
   __DATA.__data: 0xcd
   __DATA.__common: 0x90

   __DATA_CONST.__auth_ptr: 0x8
   Functions: 212
   Symbols:   0
-  CStrings:  472
+  CStrings:  470
 
Functions:
~ sub_fffffff00930cfe8 -> sub_fffffff0092488c8 : 5804 -> 5668
~ sub_fffffff00931d01c -> sub_fffffff009258874 : 2336 -> 2136
~ sub_fffffff00931d93c -> sub_fffffff0092590cc : 116 -> 112
CStrings:
- "%s: Failed to set WAEQ to %d (ret=%d)\n"
- "chg-disable-inductive-fw-reload-on-crash"
```
