## BTLEServer

> `/usr/sbin/BTLEServer`

### Sections with Same Size but Changed Content

- `__TEXT.__gcc_except_tab`
- `__TEXT.__info_plist`
- `__DATA_CONST.__const`
- `__DATA_CONST.__objc_classlist`
- `__DATA_CONST.__objc_catlist`
- `__DATA_CONST.__objc_protolist`
- `__DATA_CONST.__objc_superrefs`
- `__DATA_CONST.__objc_arraydata`
- `__DATA_CONST.__objc_arrayobj`
- `__DATA_CONST.__objc_dictobj`
- `__DATA_CONST.__auth_ptr`
- `__DATA.__objc_data`
- `__DATA.__data`

```diff

-2700.39.0.0.0
-  __TEXT.__text: 0x7f8ec
-  __TEXT.__auth_stubs: 0x10f0
-  __TEXT.__objc_stubs: 0xcf80
-  __TEXT.__objc_methlist: 0x7e94
-  __TEXT.__const: 0x900
-  __TEXT.__cstring: 0x363c
-  __TEXT.__objc_methname: 0x13364
-  __TEXT.__oslogstring: 0xd8d6
+2701.4.0.0.0
+  __TEXT.__text: 0x80334
+  __TEXT.__auth_stubs: 0x1100
+  __TEXT.__objc_stubs: 0xd0e0
+  __TEXT.__objc_methlist: 0x7f1c
+  __TEXT.__const: 0x920
+  __TEXT.__cstring: 0x36a0
+  __TEXT.__objc_methname: 0x134d2
+  __TEXT.__oslogstring: 0xd9f9
   __TEXT.__objc_classname: 0x900
   __TEXT.__objc_methtype: 0x318a
   __TEXT.__gcc_except_tab: 0x13c4
   __TEXT.__dlopen_cstrs: 0x197
   __TEXT.__ustring: 0xc6
   __TEXT.__info_plist: 0x3f4
-  __TEXT.__unwind_info: 0x1c18
+  __TEXT.__unwind_info: 0x1c28
   __DATA_CONST.__const: 0x17c0
-  __DATA_CONST.__cfstring: 0x4ca0
+  __DATA_CONST.__cfstring: 0x4d40
   __DATA_CONST.__objc_classlist: 0x2c8
   __DATA_CONST.__objc_catlist: 0x38
   __DATA_CONST.__objc_protolist: 0xd8
   __DATA_CONST.__objc_imageinfo: 0x8
   __DATA_CONST.__objc_superrefs: 0x280
-  __DATA_CONST.__objc_intobj: 0xa80
+  __DATA_CONST.__objc_intobj: 0xac8
   __DATA_CONST.__objc_arraydata: 0x2f8
   __DATA_CONST.__objc_arrayobj: 0x138
   __DATA_CONST.__objc_dictobj: 0x118
   __DATA_CONST.__objc_doubleobj: 0x10
-  __DATA_CONST.__auth_got: 0x890
-  __DATA_CONST.__got: 0x9b0
+  __DATA_CONST.__auth_got: 0x898
+  __DATA_CONST.__got: 0x9b8
   __DATA_CONST.__auth_ptr: 0x20
-  __DATA.__objc_const: 0xfcb8
-  __DATA.__objc_selrefs: 0x42f0
-  __DATA.__objc_ivar: 0x8a0
+  __DATA.__objc_const: 0xfd58
+  __DATA.__objc_selrefs: 0x4350
+  __DATA.__objc_ivar: 0x8ac
   __DATA.__objc_data: 0x1bd0
   __DATA.__data: 0xa50
   __DATA.__bss: 0x1d8

   - /usr/lib/libSystem.B.dylib
   - /usr/lib/libc++.1.dylib
   - /usr/lib/libobjc.A.dylib
-  Functions: 3167
-  Symbols:   572
-  CStrings:  5257
+  Functions: 3179
+  Symbols:   574
+  CStrings:  5286
 
Symbols:
+ _MGGetStringAnswer
+ _OBJC_CLASS_$_UARPDeviceProperties
CStrings:
+ "Classic"
+ "DeviceClass"
+ "DeviceSupportsApplePencil"
+ "ExperimentalUSBPencilSupport"
+ "LE"
+ "PencilPairing"
+ "Received UARP 0x02 report, but the UARP interface is nil"
+ "T@\"NSMutableData\",R,N,V_uarpData"
+ "T@\"NSObject<OS_dispatch_group>\",R,N,V_groupUARP"
+ "T@,&,N,V_uarp"
+ "_groupUARP"
+ "_uarp"
+ "_uarpData"
+ "decOpportunisticConnection only supported for LE peripherals (%u)"
+ "decOpportunisticConnection refCount:%ld %@ (%@)"
+ "deviceInactivityTimeout for device %@"
+ "deviceInactivityTimeout:"
+ "deviceNoFirmwareUpdateAvailable:"
+ "didUpdateNotificationStateForCharacteristic - peripheral:%@ characteristic:%@ error:%@ transport:%@"
+ "getUARPHIDReportDescriptor"
+ "groupUARP"
+ "handleUARPData"
+ "iPhone"
+ "incOpportunisticConnection only supported for LE peripherals. Current peripheral is connected over %@ (%@)"
+ "incOpportunisticConnection refCount:%ld %@ (%@)"
+ "initWithUUID:delegate:delegateQueue:deviceProperties:"
+ "setNumPacketRetries:"
+ "setTimeoutActivity:"
+ "setTimeoutPacketRetry:"
+ "setUarp:"
+ "uarp"
+ "uarpData"
+ "usesModifiedNominalParameters"
- "decOpportunisticConnection refCount:%ld %@"
- "didUpdateNotificationStateForCharacteristic - peripheral:%@ characteristic:%@ error:%@"
- "incOpportunisticConnection refCount:%ld %@"
- "initWithUUID:delegate:delegateQueue:"
```
