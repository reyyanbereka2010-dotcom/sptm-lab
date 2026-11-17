## CoreDuet

> `/System/Library/PrivateFrameworks/CoreDuet.framework/CoreDuet`

```diff

-1971.0.0.0.0
-  __TEXT.__text: 0x18fcf8
+1977.0.0.0.0
+  __TEXT.__text: 0x1904f4
   __TEXT.__objc_methlist: 0x11734
-  __TEXT.__cstring: 0x15d00
-  __TEXT.__const: 0x5b8
-  __TEXT.__oslogstring: 0x18e01
-  __TEXT.__gcc_except_tab: 0x73ec
+  __TEXT.__cstring: 0x15d8f
+  __TEXT.__const: 0x5d0
+  __TEXT.__oslogstring: 0x18dbb
+  __TEXT.__gcc_except_tab: 0x7408
   __TEXT.__dlopen_cstrs: 0xb6
-  __TEXT.__unwind_info: 0x54a8
+  __TEXT.__unwind_info: 0x54b0
   __TEXT.__objc_stubs: 0x0
   __TEXT.__auth_stubs: 0x0
   __TEXT.__objc_classname: 0x0

   __DATA_CONST.__objc_catlist: 0x78
   __DATA_CONST.__objc_protolist: 0x220
   __DATA_CONST.__objc_imageinfo: 0x8
-  __DATA_CONST.__objc_selrefs: 0x8080
+  __DATA_CONST.__objc_selrefs: 0x80a8
   __DATA_CONST.__objc_protorefs: 0x70
   __DATA_CONST.__objc_superrefs: 0x698
   __DATA_CONST.__objc_arraydata: 0x710
-  __DATA_CONST.__got: 0x11a0
+  __DATA_CONST.__got: 0x11a8
   __AUTH_CONST.__const: 0x1b20
-  __AUTH_CONST.__cfstring: 0x12d40
+  __AUTH_CONST.__cfstring: 0x12d60
   __AUTH_CONST.__objc_const: 0x22ec0
   __AUTH_CONST.__objc_intobj: 0x22c8
   __AUTH_CONST.__objc_doubleobj: 0x50
   __AUTH_CONST.__objc_arrayobj: 0x630
   __AUTH_CONST.__objc_dictobj: 0xc8
-  __AUTH_CONST.__auth_got: 0xa70
+  __AUTH_CONST.__auth_got: 0xa80
   __AUTH_CONST.__auth_ptr: 0x0
-  __AUTH.__objc_data: 0x5050
+  __AUTH.__objc_data: 0x4f38
   __DATA.__objc_ivar: 0x177c
   __DATA.__data: 0x1a40
-  __DATA.__bss: 0xd70
+  __DATA.__bss: 0xd68
   __DATA.__common: 0x38
-  __DATA_DIRTY.__objc_data: 0x2940
-  __DATA_DIRTY.__bss: 0x220
+  __DATA_DIRTY.__objc_data: 0x2a58
+  __DATA_DIRTY.__bss: 0x228
   - /System/Library/Frameworks/Accelerate.framework/Accelerate
   - /System/Library/Frameworks/CloudKit.framework/CloudKit
   - /System/Library/Frameworks/CoreData.framework/CoreData

   - /System/Library/PrivateFrameworks/ProtocolBuffer.framework/ProtocolBuffer
   - /System/Library/PrivateFrameworks/Rapport.framework/Rapport
   - /System/Library/PrivateFrameworks/SoftLinking.framework/SoftLinking
+  - /System/Library/PrivateFrameworks/TCC.framework/TCC
   - /usr/lib/libSystem.B.dylib
   - /usr/lib/libarchive.2.dylib
   - /usr/lib/libcompression.dylib
   - /usr/lib/libobjc.A.dylib
-  Functions: 8792
-  Symbols:   13366
-  CStrings:  4651
+  Functions: 8794
+  Symbols:   13371
+  CStrings:  4656
 
Symbols:
+ _CFStringNormalize
+ _TCCAccessCopyBundleIdentifiersDisabledForService
+ __CDNonASCIIDigitRangeStarts
+ __CDStringByConvertingPhoneNumberStringToASCII
+ ___block_descriptor_136_e8_32s40s48s56s64s72s80r88r96r104r112r120r_e5_v8?0ls32l8r80l8r88l8s40l8s48l8s56l8r96l8s64l8s72l8r104l8r112l8r120l8
+ _kTCCServiceSiriAccess
- ___block_descriptor_120_e8_32s40s48s56s64s72r80r88r96r_e5_v8?0ls32l8s40l8s48l8s56l8r72l8s64l8r80l8r88l8r96l8
Functions:
~ ___64-[_CDSiriLearningSettings _startWithCallback:invokeCallbackNow:]_block_invoke : 728 -> 724
~ -[_DKKnowledgeStorage _tombstoneObjectsMatchingPredicate:batchSize:error:] : 1572 -> 1908
~ +[_CDSiriLearningSettings uncachedAllLearningDisabledBundleIDs] : 60 -> 104
+ _OUTLINED_FUNCTION_2
- _OUTLINED_FUNCTION_2
- _OUTLINED_FUNCTION_6
~ _OUTLINED_FUNCTION_2 : 16 -> 32
~ _OUTLINED_FUNCTION_2 : 28 -> 16
+ _OUTLINED_FUNCTION_2
~ ___74-[_DKKnowledgeStorage _tombstoneObjectsMatchingPredicate:batchSize:error:]_block_invoke : 552 -> 820
~ +[_CDContactResolver normalizedStringFromContactString:] : 148 -> 180
+ _OUTLINED_FUNCTION_59
~ +[_CDContactResolver resolveContactIdentifier:usingStore:] : 588 -> 604
~ +[_CDContactResolver resolveContactIfPossibleFromContactIdentifierString:usingStore:] : 304 -> 332
~ -[_DKCoreDataStorage deleteStorageFor:] : 864 -> 788
+ __CDStringByConvertingPhoneNumberStringToASCII
~ ___41+[_CDSiriLearningSettings sharedInstance]_block_invoke : 412 -> 452
~ -[_CDSiriLearningSettings _startWithCallback:invokeCallbackNow:] : 404 -> 464
~ -[_CDSiriLearningSettings startSanitizingKnowledgeStore:] : 124 -> 128
~ -[_CDSiriLearningSettings startSanitizingInteractionStore:] : 124 -> 128
~ -[_CDSiriLearningSettings stopSanitizing] : 172 -> 176
- -[_DKCoreDataStorage deleteStorageFor:].cold.2
+ __CDStringByConvertingPhoneNumberStringToASCII.cold.1
CStrings:
+ "AppExclusions"
+ "Error checking Siri Learning access (errno %{darwin.errno}d). Attempting checks but they may not work."
+ "IntelligenceFlow"
+ "Process has access to Siri Learning toggles."
+ "Unable to access Siri Learning toggles. Disabling checks."
+ "com.apple.tcc.access.changed"
+ "com.apple.tccd"
+ "creationDate > %@ OR (creationDate == %@ AND uuid > %@)"
+ "mach-lookup"
- "Creating shell PSC to truncate storage."
- "Error checking preferences access (errno %{darwin.errno}d). Attempting checks but they may not work."
- "Process has access to preferences for Siri Learning toggles."
- "Unable to access preferences for Siri Learning toggles. Disabling checks."
```
