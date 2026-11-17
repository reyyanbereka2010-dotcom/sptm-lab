## AssistantSettingsSupport

> `/System/Library/PrivateFrameworks/AssistantSettingsSupport.framework/AssistantSettingsSupport`

```diff

-3600.55.37.11.4
-  __TEXT.__text: 0x84764
-  __TEXT.__objc_methlist: 0x2e38
+3605.31.1.11.2
+  __TEXT.__text: 0x854ec
+  __TEXT.__objc_methlist: 0x2e58
   __TEXT.__const: 0x2fb4
-  __TEXT.__gcc_except_tab: 0x7c8
-  __TEXT.__cstring: 0x6e78
-  __TEXT.__oslogstring: 0x201e
+  __TEXT.__gcc_except_tab: 0x7dc
+  __TEXT.__cstring: 0x7078
+  __TEXT.__oslogstring: 0x21ae
   __TEXT.__ustring: 0xc
   __TEXT.__dlopen_cstrs: 0x3dc
   __TEXT.__constg_swiftt: 0x13c0
-  __TEXT.__swift5_typeref: 0x31d6
-  __TEXT.__swift5_reflstr: 0xabf
-  __TEXT.__swift5_fieldmd: 0x938
+  __TEXT.__swift5_typeref: 0x31de
+  __TEXT.__swift5_reflstr: 0xadf
+  __TEXT.__swift5_fieldmd: 0x944
   __TEXT.__swift5_builtin: 0x8c
   __TEXT.__swift5_assocty: 0x2d8
   __TEXT.__swift5_proto: 0x148

   __TEXT.__swift_as_entry: 0xc8
   __TEXT.__swift_as_ret: 0xc4
   __TEXT.__swift_as_cont: 0x154
-  __TEXT.__unwind_info: 0x1ea0
+  __TEXT.__unwind_info: 0x1ee0
   __TEXT.__eh_frame: 0x1c7c
   __TEXT.__objc_stubs: 0x0
   __TEXT.__auth_stubs: 0x0
   __TEXT.__objc_classname: 0x0
   __TEXT.__objc_methname: 0x0
   __TEXT.__objc_methtype: 0x0
-  __DATA_CONST.__const: 0xd70
+  __DATA_CONST.__const: 0xdb8
   __DATA_CONST.__objc_classlist: 0x220
   __DATA_CONST.__objc_protolist: 0xc0
   __DATA_CONST.__objc_imageinfo: 0x8
-  __DATA_CONST.__objc_selrefs: 0x2480
+  __DATA_CONST.__objc_selrefs: 0x24a8
   __DATA_CONST.__objc_protorefs: 0x38
   __DATA_CONST.__objc_superrefs: 0xc8
   __DATA_CONST.__objc_arraydata: 0xa8
-  __DATA_CONST.__got: 0xcf8
+  __DATA_CONST.__got: 0xd18
   __AUTH_CONST.__const: 0x2468
-  __AUTH_CONST.__cfstring: 0x3fc0
+  __AUTH_CONST.__cfstring: 0x4080
   __AUTH_CONST.__objc_const: 0x4e70
   __AUTH_CONST.__objc_dictobj: 0x50
   __AUTH_CONST.__objc_intobj: 0x78
   __AUTH_CONST.__objc_arrayobj: 0x48
-  __AUTH_CONST.__auth_got: 0x14e8
-  __AUTH_CONST.__auth_ptr: 0x910
+  __AUTH_CONST.__auth_got: 0x14f0
+  __AUTH_CONST.__auth_ptr: 0x918
   __AUTH.__objc_data: 0x1d88
   __AUTH.__data: 0x710
   __DATA.__objc_ivar: 0x2f0
-  __DATA.__data: 0x1638
+  __DATA.__data: 0x1690
   __DATA.__bss: 0x28b8
   __DATA.__common: 0xb0
   __DATA_DIRTY.__objc_data: 0x810

   - /usr/lib/swift/libswiftQuartzCore.dylib
   - /usr/lib/swift/libswiftSceneKit.dylib
   - /usr/lib/swift/libswiftSpatial.dylib
-  - /usr/lib/swift/libswiftSpriteKit.dylib
   - /usr/lib/swift/libswiftUniformTypeIdentifiers.dylib
   - /usr/lib/swift/libswiftXPC.dylib
   - /usr/lib/swift/libswift_Builtin_float.dylib

   - /usr/lib/swift/libswift_StringProcessing.dylib
   - /usr/lib/swift/libswiftos.dylib
   - /usr/lib/swift/libswiftsimd.dylib
-  Functions: 2629
-  Symbols:   2766
-  CStrings:  986
+  Functions: 2649
+  Symbols:   2774
+  CStrings:  1003
 
Symbols:
+ +[SRUIFSiriFeatureFlag(SWEFeatureFlags) isContinuousConversationHomepodEnabled]
+ -[AssistantController _showLinwoodHomeAlertIfNeeded]
+ -[AssistantController presentDisableAppleIntelligenceSiriAlert]
+ GCC_except_table132
+ GCC_except_table149
+ GCC_except_table154
+ GCC_except_table171
+ GCC_except_table174
+ GCC_except_table181
+ GCC_except_table185
+ GCC_except_table202
+ GCC_except_table204
+ GCC_except_table215
+ GCC_except_table225
+ ___52-[AssistantController _showLinwoodHomeAlertIfNeeded]_block_invoke
+ ___52-[AssistantController _showLinwoodHomeAlertIfNeeded]_block_invoke_2
+ ___63-[AssistantController presentDisableAppleIntelligenceSiriAlert]_block_invoke
+ ___block_descriptor_40_e8_32w_e20_v20?0"NSError"8B16lw32l8
+ ___block_descriptor_49_e8_32s40w_e5_v8?0lw40l8s32l8
+ _symbolic _____Sg 12FindMyLocate12ClientTargetV
- GCC_except_table143
- GCC_except_table148
- GCC_except_table165
- GCC_except_table168
- GCC_except_table175
- GCC_except_table179
- GCC_except_table196
- GCC_except_table198
- GCC_except_table209
- GCC_except_table219
- __swift_FORCE_LOAD_$_swiftSpriteKit
- __swift_FORCE_LOAD_$_swiftSpriteKit_$_AssistantSettingsSupport
CStrings:
+ "%s Error fetching Linwood enablement status for Home devices, continue to disable. %@"
+ "%s Returning early due to block deallocation."
+ "%s User does not have Linwood enabled on any home devices."
+ "%s User has at least one home device with Linwood enabled, showing alert."
+ "%s presentDisableAppleIntelligenceSiriAlert cancel selected"
+ "%s presentDisableAppleIntelligenceSiriAlert turn off selected"
+ "-[AssistantController _showLinwoodHomeAlertIfNeeded]_block_invoke"
+ "-[AssistantController _showLinwoodHomeAlertIfNeeded]_block_invoke_2"
+ "-[AssistantController presentDisableAppleIntelligenceSiriAlert]_block_invoke"
+ "ASSISTANT_DISABLE_APPLE_INTELLIGENCE_CANCEL"
+ "ASSISTANT_DISABLE_APPLE_INTELLIGENCE_CONFIRMATION"
+ "ASSISTANT_DISABLE_APPLE_INTELLIGENCE_PROMPT"
+ "ASSISTANT_DISABLE_APPLE_INTELLIGENCE_TITLE"
+ "AssistantSettings-J490"
+ "AssistantSettings-LinwoodTVOS"
+ "continuous_conversation_homepod"
+ "v20@?0@\"NSError\"8B16"
```
