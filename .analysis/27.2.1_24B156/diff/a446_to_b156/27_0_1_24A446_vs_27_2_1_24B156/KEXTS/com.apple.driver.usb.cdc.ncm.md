## com.apple.driver.usb.cdc.ncm

> `com.apple.driver.usb.cdc.ncm`

```diff

-397.0.0.0.0
-  __TEXT.__cstring: 0x2414
+404.40.4.0.0
+  __TEXT.__cstring: 0x248b
   __TEXT.__const: 0xca
-  __TEXT_EXEC.__text: 0xd950
+  __TEXT_EXEC.__text: 0xda40
   __TEXT_EXEC.__auth_stubs: 0x5c0
   __DATA.__data: 0xc8
   __DATA.__common: 0x100

   __DATA_CONST.__got: 0x88
   Functions: 355
   Symbols:   0
-  CStrings:  239
+  CStrings:  241
 
Functions:
~ sub_fffffff0094b3338 -> sub_fffffff0094ed4e8 : 164 -> 260
~ sub_fffffff0094b66c0 -> sub_fffffff0094f08d0 : 404 -> 548
CStrings:
+ "Patching invalid NCM 1.1 NTB parameter wNdpInAlignment %d\n"
+ "Patching invalid NCM 1.1 NTB parameter wNdpOutAlignment %d\n"
```
