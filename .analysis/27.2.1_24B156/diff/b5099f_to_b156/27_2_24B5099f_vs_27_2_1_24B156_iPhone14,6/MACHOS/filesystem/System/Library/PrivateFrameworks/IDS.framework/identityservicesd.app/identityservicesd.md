## identityservicesd

> `/System/Library/PrivateFrameworks/IDS.framework/identityservicesd.app/identityservicesd`

### Sections with Same Size but Changed Content

- `__TEXT.__const`
- `__TEXT.__swift5_typeref`
- `__TEXT.__constg_swiftt`
- `__TEXT.__swift5_proto`
- `__TEXT.__swift_as_entry`
- `__TEXT.__swift_as_ret`
- `__TEXT.__swift_as_cont`
- `__TEXT.__swift5_acfuncs`
- `__TEXT.__eh_frame`
- `__DATA_CONST.__objc_classlist`
- `__DATA_CONST.__objc_catlist`
- `__DATA_CONST.__objc_protolist`
- `__DATA_CONST.__objc_protorefs`
- `__DATA_CONST.__objc_superrefs`
- `__DATA_CONST.__objc_intobj`
- `__DATA_CONST.__objc_arraydata`
- `__DATA_CONST.__objc_arrayobj`
- `__DATA_CONST.__objc_dictobj`
- `__DATA_CONST.__auth_got`
- `__DATA_CONST.__auth_ptr`
- `__DATA.__objc_data`
- `__DATA.__data`

```diff

-2003.200.61.0.0
-  __TEXT.__text: 0xaefc74
+2003.200.71.2.5
+  __TEXT.__text: 0xaf1070
   __TEXT.__auth_stubs: 0x7a30
-  __TEXT.__objc_stubs: 0x4b260
-  __TEXT.__objc_methlist: 0x2cd74
+  __TEXT.__objc_stubs: 0x4b2c0
+  __TEXT.__objc_methlist: 0x2cd94
   __TEXT.__const: 0x6f538
-  __TEXT.__gcc_except_tab: 0x24d2c
-  __TEXT.__objc_methname: 0x7de75
-  __TEXT.__cstring: 0x5b8c9
-  __TEXT.__oslogstring: 0x8c1e3
+  __TEXT.__gcc_except_tab: 0x24d74
+  __TEXT.__objc_methname: 0x7df25
+  __TEXT.__cstring: 0x5ba49
+  __TEXT.__oslogstring: 0x8c453
   __TEXT.__objc_classname: 0x8c08
   __TEXT.__objc_methtype: 0x14579
   __TEXT.__dlopen_cstrs: 0x148

   __TEXT.__swift_as_ret: 0x39c
   __TEXT.__swift_as_cont: 0x5a4
   __TEXT.__swift5_acfuncs: 0xf0
-  __TEXT.__unwind_info: 0x17a58
+  __TEXT.__unwind_info: 0x17a70
   __TEXT.__eh_frame: 0x13a2c
-  __DATA_CONST.__const: 0x31878
-  __DATA_CONST.__cfstring: 0x37b40
+  __DATA_CONST.__const: 0x318a8
+  __DATA_CONST.__cfstring: 0x37be0
   __DATA_CONST.__objc_classlist: 0x1530
   __DATA_CONST.__objc_catlist: 0x50
   __DATA_CONST.__objc_protolist: 0x840

   __DATA_CONST.__objc_dictobj: 0xc8
   __DATA_CONST.__objc_doubleobj: 0x10
   __DATA_CONST.__auth_got: 0x3d28
-  __DATA_CONST.__got: 0x46f8
+  __DATA_CONST.__got: 0x4700
   __DATA_CONST.__auth_ptr: 0x1058
-  __DATA.__objc_const: 0x538d0
-  __DATA.__objc_selrefs: 0x17418
-  __DATA.__objc_ivar: 0x3598
+  __DATA.__objc_const: 0x538f0
+  __DATA.__objc_selrefs: 0x17430
+  __DATA.__objc_ivar: 0x359c
   __DATA.__objc_data: 0xfd88
   __DATA.__data: 0x172f8
   __DATA.__crash_info: 0x148

   - /usr/lib/swift/libswift_Concurrency.dylib
   - /usr/lib/swift/libswiftos.dylib
   - /usr/lib/swift/libswiftsimd.dylib
-  Functions: 32979
-  Symbols:   2990
-  CStrings:  33618
+  Functions: 32992
+  Symbols:   2991
+  CStrings:  33632
 
Symbols:
+ _IDSGroupSessionClientParametersKey
CStrings:
+ "21:09:35"
+ "Can not ingest remote participant leave notification as cleanUpBlock not set!"
+ "Dropping Group Agent message with type: %lu as it is not valid! { clientServiceName: %@, topic: %@ }"
+ "HomeAccessory"
+ "IDSGroupSessionMessageParticipantUpdateTypeParticipantLeft"
+ "Nov  2 2026"
+ "_allowGroupAgentPayloadWithClientServiceName:forTopic:"
+ "_cleanUpBlock"
+ "_isSupportPhoneCallRelayOptimizationFlagSet"
+ "_notifyLeaveWithOptions:"
+ "_notifyLeaveWithOptions: cannot notify leave for session: %@ destinationsArray: %@ localURI: %@ account: %@"
+ "_notifyLeaveWithOptions: sending remote participant left notification for session: %@ destinationsArray: %@ localURI: %@ account: %@"
+ "browse_handler: invalid message type: %lu from destination: %@"
+ "browse_handler: received participant left, message: %@ from destination: %@"
+ "browse_handler: remote left notification received with nil sessionID."
+ "endpointContextForService:trustCircles:parameters:completion:"
+ "hello (controlChannelVersion: [%@], productName: [%@], productVersion: [%@], productBuildVersion: [%@], model: [%@], protocol: %@ minCompatibilityVersion: %@ maxCompatibilityVersion: %@ deviceUniqueID: %@ instanceID: %@, supportIPsecLink:%@, isTinker: %@, supportPhoneCallRelayOptimization: %@)"
+ "ids-disable-remote-app-intents-over-QR-v2"
+ "ids-disable-remote-app-intents-watch-over-QR-v2"
+ "ids-disable-siri-over-QR-v2"
+ "ids-disable-siri-watch-over-QR-v2"
+ "registerEntitledAgent: not requiring %s on this device class"
+ "startDataChannelWithDevice: nw_quic_set_phone_call_relay_optimization: %@ for %@"
- "22:39:06"
- "Sep 27 2026"
- "endpointContextForService:trustCircles:completion:"
- "hello (controlChannelVersion: [%@], productName: [%@], productVersion: [%@], productBuildVersion: [%@], model: [%@], protocol: %@ minCompatibilityVersion: %@ maxCompatibilityVersion: %@ deviceUniqueID: %@ instanceID: %@, supportIPsecLink:%@, isTinker: %@)"
- "ids-disable-remote-app-intents-over-QR"
- "ids-disable-remote-app-intents-watch-over-QR"
- "ids-disable-siri-over-QR"
- "ids-disable-siri-watch-over-QR"
- "peelDatagramConnectionForService:nw_quic_set_phone_call_relay_optimization"
```
