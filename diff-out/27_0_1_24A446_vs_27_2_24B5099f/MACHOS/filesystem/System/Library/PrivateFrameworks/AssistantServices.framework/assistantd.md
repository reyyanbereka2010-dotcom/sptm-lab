## assistantd

> `/System/Library/PrivateFrameworks/AssistantServices.framework/assistantd`

### Sections with Same Size but Changed Content

- `__TEXT.__dlopen_cstrs`
- `__TEXT.__eh_frame`
- `__DATA_CONST.__objc_catlist`
- `__DATA_CONST.__objc_dictobj`
- `__DATA_CONST.__auth_ptr`

```diff

-3600.68.61.11.11
-  __TEXT.__text: 0x372e38
-  __TEXT.__auth_stubs: 0x3870
-  __TEXT.__objc_stubs: 0x47540
-  __TEXT.__objc_methlist: 0x23798
-  __TEXT.__const: 0xed40
+3605.30.1.1.1
+  __TEXT.__text: 0x387534
+  __TEXT.__auth_stubs: 0x3930
+  __TEXT.__objc_stubs: 0x48ac0
+  __TEXT.__objc_methlist: 0x24460
+  __TEXT.__const: 0xede8
   __TEXT.__dlopen_cstrs: 0x9e9
-  __TEXT.__gcc_except_tab: 0x3ae4
-  __TEXT.__cstring: 0x52f49
-  __TEXT.__oslogstring: 0x45eeb
-  __TEXT.__objc_classname: 0x51d5
-  __TEXT.__objc_methname: 0x61dac
-  __TEXT.__objc_methtype: 0xffaf
-  __TEXT.__ustring: 0x32
-  __TEXT.__info_plist: 0x69c
-  __TEXT.__unwind_info: 0xa548
+  __TEXT.__gcc_except_tab: 0x3e48
+  __TEXT.__cstring: 0x5572e
+  __TEXT.__oslogstring: 0x4b564
+  __TEXT.__objc_classname: 0x532c
+  __TEXT.__objc_methname: 0x6435e
+  __TEXT.__objc_methtype: 0x10465
+  __TEXT.__ustring: 0x98
+  __TEXT.__info_plist: 0x719
+  __TEXT.__unwind_info: 0xa978
   __TEXT.__eh_frame: 0x48
-  __DATA_CONST.__const: 0x14400
-  __DATA_CONST.__cfstring: 0x123e0
-  __DATA_CONST.__objc_classlist: 0xd40
+  __DATA_CONST.__const: 0x14a30
+  __DATA_CONST.__cfstring: 0x13040
+  __DATA_CONST.__objc_classlist: 0xd70
   __DATA_CONST.__objc_catlist: 0x630
-  __DATA_CONST.__objc_protolist: 0x728
+  __DATA_CONST.__objc_protolist: 0x758
   __DATA_CONST.__objc_imageinfo: 0x8
-  __DATA_CONST.__objc_protorefs: 0x98
-  __DATA_CONST.__objc_superrefs: 0xb10
-  __DATA_CONST.__objc_arraydata: 0x480
-  __DATA_CONST.__objc_arrayobj: 0x198
-  __DATA_CONST.__objc_intobj: 0x8d0
+  __DATA_CONST.__objc_protorefs: 0xa0
+  __DATA_CONST.__objc_superrefs: 0xb38
+  __DATA_CONST.__objc_arraydata: 0x530
+  __DATA_CONST.__objc_arrayobj: 0x1f8
+  __DATA_CONST.__objc_intobj: 0x8e8
   __DATA_CONST.__objc_dictobj: 0x2f8
   __DATA_CONST.__objc_doubleobj: 0x30
   __DATA_CONST.__objc_floatobj: 0x30
-  __DATA_CONST.__auth_got: 0x1c48
-  __DATA_CONST.__got: 0x3e78
+  __DATA_CONST.__auth_got: 0x1ca8
+  __DATA_CONST.__got: 0x3ec0
   __DATA_CONST.__auth_ptr: 0x28
-  __DATA.__objc_const: 0x34cf0
-  __DATA.__objc_selrefs: 0x15638
-  __DATA.__objc_ivar: 0x26a0
-  __DATA.__objc_data: 0x8480
-  __DATA.__data: 0x5d60
-  __DATA.__bss: 0xde0
+  __DATA.__objc_const: 0x35e28
+  __DATA.__objc_selrefs: 0x15c98
+  __DATA.__objc_ivar: 0x27d8
+  __DATA.__objc_data: 0x8660
+  __DATA.__data: 0x5fa0
+  __DATA.__bss: 0xea8
   __DATA.__common: 0xa18
   - /System/Library/Frameworks/AVFAudio.framework/AVFAudio
   - /System/Library/Frameworks/AVFoundation.framework/AVFoundation

   - /System/Library/PrivateFrameworks/CoreSpeechFoundation.framework/CoreSpeechFoundation
   - /System/Library/PrivateFrameworks/CoreUtils.framework/CoreUtils
   - /System/Library/PrivateFrameworks/CrashReporterSupport.framework/CrashReporterSupport
+  - /System/Library/PrivateFrameworks/DeviceConfiguration.framework/DeviceConfiguration
   - /System/Library/PrivateFrameworks/DialogEngine.framework/DialogEngine
   - /System/Library/PrivateFrameworks/FeatureStore.framework/FeatureStore
   - /System/Library/PrivateFrameworks/FeedbackLogger.framework/FeedbackLogger

   - /usr/lib/libobjc.A.dylib
   - /usr/lib/libresolv.9.dylib
   - /usr/lib/libz.1.dylib
-  Functions: 14642
-  Symbols:   3007
+  Functions: 14975
+  Symbols:   3026
   CStrings:  0
 
Symbols:
+ _AFDaemonIsExitingCleanly
+ _AFDaemonWillExitCleanlyNotification
+ _AFHasMicrophone
+ _AFIsHomePod
+ _AFProcessIsAssistantDaemon
+ _CC_SHA256
+ _OBJC_CLASS_$_DCUserConsumer
+ _OBJC_CLASS_$_INSAnalytics
+ _OBJC_CLASS_$_SAPhoneClientCoordinationPhoneCall
+ _OBJC_CLASS_$_SCDADeviceNameInfo
+ _OBJC_CLASS_$_SCDAElectionLedger
+ _TCCAccessCopyBundleIdentifiersDisabledForService
+ _TCCAccessReset
+ __AFPreferencesAnnounceOnHeadphonesCachedEligibility
+ __AFPreferencesAnnouncementPlatformOverride
+ __AFPreferencesIsAnnouncementPlatformOverrideActive
+ _audit_token_to_pidversion
+ _clock_gettime_nsec_np
+ _dispatch_block_cancel
+ _dispatch_block_create
+ _dispatch_block_wait
+ _kAFLocalTurnStatusServiceEntitlement
+ _kAFLocalTurnStatusServiceMachServiceName
- _AFIsHorseman
- _AFVisualIntelligenceCameraRestricted
- __AFBackedUpPreferencesBoolValueForKey
- _kAFCloudSyncEnabledKey
```
