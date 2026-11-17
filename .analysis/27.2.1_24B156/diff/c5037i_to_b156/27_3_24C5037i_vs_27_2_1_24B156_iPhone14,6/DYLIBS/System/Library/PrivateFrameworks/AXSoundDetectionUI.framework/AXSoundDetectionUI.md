## AXSoundDetectionUI

> `/System/Library/PrivateFrameworks/AXSoundDetectionUI.framework/AXSoundDetectionUI`

```diff

-543.2.11.0.0
-  __TEXT.__text: 0x57384
+543.2.5.0.0
+  __TEXT.__text: 0x56fbc
   __TEXT.__objc_methlist: 0x2344
   __TEXT.__const: 0xa18
   __TEXT.__oslogstring: 0x65b6

   __TEXT.__swift_as_cont: 0x70
   __TEXT.__gcc_except_tab: 0x344
   __TEXT.__dlopen_cstrs: 0x13e
-  __TEXT.__unwind_info: 0x1070
+  __TEXT.__unwind_info: 0x1078
   __TEXT.__eh_frame: 0x8b0
   __TEXT.__objc_stubs: 0x0
   __TEXT.__auth_stubs: 0x0

   __DATA_CONST.__objc_selrefs: 0x15c8
   __DATA_CONST.__objc_protorefs: 0x80
   __DATA_CONST.__objc_superrefs: 0xa8
-  __DATA_CONST.__got: 0x600
+  __DATA_CONST.__got: 0x698
   __AUTH_CONST.__const: 0x1118
   __AUTH_CONST.__cfstring: 0xf60
   __AUTH_CONST.__objc_const: 0x3678
   __AUTH_CONST.__objc_intobj: 0xf0
-  __AUTH_CONST.__auth_got: 0xa20
+  __AUTH_CONST.__auth_got: 0xa18
   __AUTH_CONST.__auth_ptr: 0x200
   __AUTH.__objc_data: 0x1588
   __AUTH.__data: 0x300

   - /usr/lib/swift/libswiftos.dylib
   - /usr/lib/swift/libswiftsimd.dylib
   Functions: 1460
-  Symbols:   1653
+  Symbols:   1671
   CStrings:  636
 
Symbols:
+ _AXSDSoundDetectionTypeApplianceBeeps
+ _AXSDSoundDetectionTypeApplianceBellDings
+ _AXSDSoundDetectionTypeApplianceBuzzes
+ _AXSDSoundDetectionTypeCarHorns
+ _AXSDSoundDetectionTypeCatMeows
+ _AXSDSoundDetectionTypeCough
+ _AXSDSoundDetectionTypeDistressedBaby
+ _AXSDSoundDetectionTypeDogBarks
+ _AXSDSoundDetectionTypeDoorKnocks
+ _AXSDSoundDetectionTypeDoorbells
+ _AXSDSoundDetectionTypeFireAlarms
+ _AXSDSoundDetectionTypeGlassBreaking
+ _AXSDSoundDetectionTypeKShot
+ _AXSDSoundDetectionTypeKettle
+ _AXSDSoundDetectionTypeNone
+ _AXSDSoundDetectionTypePersonShouting
+ _AXSDSoundDetectionTypeSirenAlarms
+ _AXSDSoundDetectionTypeSmokeAlarms
+ _AXSDSoundDetectionTypeWaterRunning
- _AXSDSoundDetectionTypeForSound
Functions:
~ _AXSDSoundDetectionGenerateUserNotificationForDetectionTypeFromSource : 1752 -> 1684
~ -[AXUltronModelAssetManager _downloadAssets] : 980 -> 940
~ -[AXUltronModelAssetManager _cacheAsset:] : 500 -> 452
~ -[AXUltronModelAssetManager _supportedTypesFromAssets:] : 896 -> 848
~ ___126-[AXUltronModelAssetManager assetController:asset:downloadProgressTotalWritten:totalExpected:isStalled:expectedTimeRemaining:]_block_invoke : 548 -> 496
~ ___113-[AXUltronModelAssetManager assetController:didFinishDownloadingAsset:wasSuccessful:error:hasRemainingDownloads:]_block_invoke : 948 -> 900
~ +[AXSDDetectorManager initializeModelMap] : 804 -> 544
~ sub_2577938cc -> sub_253c14698 : 3312 -> 3032
~ sub_25779467c -> sub_253c15330 : 1164 -> 1040
```
