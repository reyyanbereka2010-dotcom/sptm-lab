## CoreUtils

> `/System/Library/PrivateFrameworks/CoreUtils.framework/CoreUtils`

```diff

-910.29.0.0.0
-  __TEXT.__text: 0x118e84
-  __TEXT.__objc_methlist: 0xa0e8
-  __TEXT.__cstring: 0x1d8d0
+910.33.0.0.0
+  __TEXT.__text: 0x118f68
+  __TEXT.__objc_methlist: 0xa120
+  __TEXT.__cstring: 0x1d8de
   __TEXT.__const: 0x229c
   __TEXT.__gcc_except_tab: 0x1bcc
   __TEXT.__oslogstring: 0x4a72
-  __TEXT.__unwind_info: 0x3a50
+  __TEXT.__unwind_info: 0x3a60
   __TEXT.__objc_stubs: 0x0
   __TEXT.__auth_stubs: 0x0
   __TEXT.__objc_classname: 0x0
   __TEXT.__objc_methname: 0x0
   __TEXT.__objc_methtype: 0x0
-  __DATA_CONST.__const: 0x2a48
+  __DATA_CONST.__const: 0x2a58
   __DATA_CONST.__objc_classlist: 0x350
   __DATA_CONST.__objc_catlist: 0x48
   __DATA_CONST.__objc_protolist: 0x158
   __DATA_CONST.__objc_imageinfo: 0x8
-  __DATA_CONST.__objc_selrefs: 0x51c0
+  __DATA_CONST.__objc_selrefs: 0x51e0
   __DATA_CONST.__objc_protorefs: 0x20
   __DATA_CONST.__objc_superrefs: 0x240
   __DATA_CONST.__objc_arraydata: 0x8
   __DATA_CONST.__got: 0x6c8
   __AUTH_CONST.__const: 0x28a8
-  __AUTH_CONST.__cfstring: 0x45a0
-  __AUTH_CONST.__objc_const: 0x13ca0
+  __AUTH_CONST.__cfstring: 0x45c0
+  __AUTH_CONST.__objc_const: 0x13cc0
   __AUTH_CONST.__objc_intobj: 0x258
   __AUTH_CONST.__objc_arrayobj: 0x18
   __AUTH_CONST.__auth_got: 0x1870

   __AUTH.__data: 0xa00
   __DATA.__objc_ivar: 0x1514
   __DATA.__data: 0x2f50
-  __DATA.__bss: 0x1400
+  __DATA.__bss: 0x1420
   __DATA.__common: 0x2a
   __DATA_DIRTY.__objc_data: 0xf0
   __DATA_DIRTY.__data: 0x88

   - /usr/lib/libSystem.B.dylib
   - /usr/lib/libobjc.A.dylib
   - /usr/lib/libz.1.dylib
-  Functions: 5821
-  Symbols:   10246
-  CStrings:  4869
+  Functions: 5824
+  Symbols:   10247
+  CStrings:  4870
 
Symbols:
+ GCC_except_table5406
+ GCC_except_table5417
+ GCC_except_table5666
+ GCC_except_table5667
+ GCC_except_table5680
+ __PairingResetThrottleBucket
+ __PairingThrottleDelayLocked
+ __SetupServerSetupCodeVerified
+ _gPairingThrottle
- GCC_except_table5405
- GCC_except_table5414
- GCC_except_table5663
- GCC_except_table5664
- GCC_except_table5677
- _gPairingThrottleCounter
- _gPairingThrottleNextTicks
- _gPairingTries
Functions:
~ _DeviceOSVersionAtOrLaterEx : 148 -> 156
~ _GestaltProductTypeStringToDeviceClass : 284 -> 312
~ -[CUPairingDaemon _activate] : 572 -> 584
~ -[CUPairingSession _activate] : 1852 -> 1824
~ __SetupServerExchange : 9492 -> 9420
~ _PairingResetThrottle : 88 -> 52
+ __PairingResetThrottleBucket
~ __PairingThrottle : 332 -> 344
~ __SetupServerAuthenticationFailed : 400 -> 312
+ __SetupServerSetupCodeVerified
+ __PairingSessionIntersectACLApplier
~ _CUGestaltDeviceClassToString : 196 -> 216
CStrings:
+ "HomeAccessory"
```
