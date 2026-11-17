## nfcd

> `/usr/libexec/nfcd`

### Sections with Same Size but Changed Content

- `__TEXT.__info_plist`
- `__DATA_CONST.__objc_classlist`
- `__DATA_CONST.__objc_catlist`
- `__DATA_CONST.__objc_protolist`
- `__DATA_CONST.__objc_protorefs`
- `__DATA_CONST.__objc_superrefs`
- `__DATA_CONST.__objc_arraydata`
- `__DATA_CONST.__objc_dictobj`
- `__DATA_CONST.__objc_arrayobj`
- `__DATA_CONST.__auth_got`
- `__DATA_CONST.__got`
- `__DATA.__objc_data`
- `__DATA.__data`

```diff

-370.42.1.0.0
-  __TEXT.__text: 0x1edfa8
+371.8.0.0.0
+  __TEXT.__text: 0x1eec18
   __TEXT.__auth_stubs: 0x1920
   __TEXT.__delay_stubs: 0x540
   __TEXT.__delay_helper: 0x1878
-  __TEXT.__objc_stubs: 0xe3c0
-  __TEXT.__objc_methlist: 0x9f4c
-  __TEXT.__const: 0x144c
-  __TEXT.__cstring: 0x23238
-  __TEXT.__oslogstring: 0x20c81
-  __TEXT.__objc_classname: 0x1d83
-  __TEXT.__objc_methname: 0x15f91
-  __TEXT.__objc_methtype: 0x4e81
+  __TEXT.__objc_stubs: 0xe3e0
+  __TEXT.__objc_methlist: 0x9fc4
+  __TEXT.__const: 0x143c
+  __TEXT.__cstring: 0x2325c
+  __TEXT.__oslogstring: 0x20d64
+  __TEXT.__objc_classname: 0x1d7c
+  __TEXT.__objc_methname: 0x1600b
+  __TEXT.__objc_methtype: 0x4e6c
   __TEXT.__info_plist: 0x690
-  __TEXT.__unwind_info: 0x2cf8
-  __DATA_CONST.__const: 0x9ae0
-  __DATA_CONST.__cfstring: 0x11920
+  __TEXT.__unwind_info: 0x2d20
+  __DATA_CONST.__const: 0x9b48
+  __DATA_CONST.__cfstring: 0x11900
   __DATA_CONST.__objc_classlist: 0x658
   __DATA_CONST.__objc_catlist: 0x18
   __DATA_CONST.__objc_protolist: 0x390
   __DATA_CONST.__objc_imageinfo: 0x8
   __DATA_CONST.__objc_protorefs: 0x1d8
   __DATA_CONST.__objc_superrefs: 0x488
-  __DATA_CONST.__objc_intobj: 0x7db8
+  __DATA_CONST.__objc_intobj: 0x7dd0
   __DATA_CONST.__objc_arraydata: 0x1ea0
   __DATA_CONST.__objc_dictobj: 0x1090
   __DATA_CONST.__objc_arrayobj: 0x378
   __DATA_CONST.__auth_got: 0xd40
   __DATA_CONST.__got: 0xa18
   __DATA_CONST.__auth_ptr: 0x18
-  __DATA.__objc_const: 0x15238
-  __DATA.__objc_selrefs: 0x4cf8
-  __DATA.__objc_ivar: 0x1180
+  __DATA.__objc_const: 0x152a0
+  __DATA.__objc_selrefs: 0x4d08
+  __DATA.__objc_ivar: 0x118c
   __DATA.__objc_data: 0x3f70
   __DATA.__data: 0x2ba0
   __DATA.__bss: 0x2d0

   - /usr/lib/libTelephonyBasebandDynamic.dylib
   - /usr/lib/libnfshared.dylib
   - /usr/lib/libobjc.A.dylib
-  Functions: 4334
+  Functions: 4351
   Symbols:   686
-  CStrings:  11583
+  CStrings:  11589
 
CStrings:
+ "%@/Library/Logs/nfcd_lpcd_false-detect-v2.plist"
+ "%{public}s:%i Dropping express capable field notification: expActive=%{public}d, sessionRequestedDrop=%{public}d, expDelayOrPaused=%{public}d"
+ "%{public}s:%i Queue error %{public}@"
+ "%{public}s:%i Session requires reader mode"
+ "%{public}s:%i Thermal pressure is moderate but cooloff already running."
+ "%{public}s:%i eUICC OS reset."
+ "-[NFSMCInterface open]"
+ "-[NFSMCInterface setReaderModeActive:]"
+ "-[NFSMCInterface updateSMC]"
+ "-[_NFHardwareManager(SessionQueue) queueSession:errorHandler:]_block_invoke"
+ "@\"NFSMCInterface\""
+ "NFCD built from (B&I) Stockholm_Base-371.8"
+ "NFSMCInterface"
+ "_currentPower"
+ "_currentTemperature"
+ "_smcInterface"
+ "getSupportedFeatures"
+ "profileConnectionDidReceiveAllowCloudSyncChangedNotification:userInfo:"
+ "q24@?0@\"NSString\"8@\"NSString\"16"
+ "queueSession:errorHandler:"
+ "removeItemAtPath:error:"
+ "sortUsingComparator:"
+ "updateSMC"
+ "v32@?0@8Q16^B24"
- "%{public}s:%i Dropping express capable field notification"
- "%{public}s:%i Invoking TTR for %d 0x%x"
- "-[NFTemperatureReporter open]"
- "-[NFTemperatureReporter setReaderModeActive:]"
- "-[NFTemperatureReporter updateTemperature:]"
- "-[_NFSeshatSession maybeTTR:appletResult:]"
- "@\"NFTemperatureReporter\""
- "NFCD built from (B&I) Stockholm_Base-370.42.1"
- "NFTemperatureReporter"
- "Result: %d Applet Result: %d"
- "Seshat Failure!"
- "_temperatureReporter"
- "descriptionWithLocale:"
- "eUICC OS reset"
- "maybeTTR:appletResult:"
- "queueSession:"
- "updateTemperature:"
- "v24@0:8I16S20"
```
