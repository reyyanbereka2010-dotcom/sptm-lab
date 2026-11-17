## RecoverDeviceUI

> `/Applications/RecoverDeviceUI.app/RecoverDeviceUI`

### Sections with Same Size but Changed Content

- `__TEXT.__const`
- `__DATA_CONST.__objc_classlist`
- `__DATA_CONST.__objc_protolist`
- `__DATA_CONST.__objc_superrefs`
- `__DATA_CONST.__objc_arrayobj`
- `__DATA.__objc_data`
- `__DATA.__data`

```diff

-2718.40.16.0.0
-  __TEXT.__text: 0x13904
-  __TEXT.__auth_stubs: 0x420
-  __TEXT.__objc_stubs: 0x3200
-  __TEXT.__objc_methlist: 0x11b0
+2718.42.1.0.0
+  __TEXT.__text: 0x13068
+  __TEXT.__auth_stubs: 0x440
+  __TEXT.__objc_stubs: 0x32c0
+  __TEXT.__objc_methlist: 0x11c8
   __TEXT.__const: 0x80
-  __TEXT.__objc_methname: 0x465a
-  __TEXT.__cstring: 0x1560
+  __TEXT.__objc_methname: 0x471c
+  __TEXT.__cstring: 0x168d
   __TEXT.__objc_classname: 0x14c
-  __TEXT.__objc_methtype: 0x16ad
-  __TEXT.__gcc_except_tab: 0x5ac
-  __TEXT.__oslogstring: 0x19e7
-  __TEXT.__unwind_info: 0x318
-  __DATA_CONST.__const: 0x4f8
-  __DATA_CONST.__cfstring: 0x1c00
+  __TEXT.__objc_methtype: 0x16ba
+  __TEXT.__gcc_except_tab: 0x5dc
+  __TEXT.__oslogstring: 0x1a07
+  __TEXT.__unwind_info: 0x328
+  __DATA_CONST.__const: 0x558
+  __DATA_CONST.__cfstring: 0x1d60
   __DATA_CONST.__objc_classlist: 0x30
   __DATA_CONST.__objc_catlist: 0x8
   __DATA_CONST.__objc_protolist: 0x40
   __DATA_CONST.__objc_imageinfo: 0x8
   __DATA_CONST.__objc_superrefs: 0x20
-  __DATA_CONST.__objc_intobj: 0x78
-  __DATA_CONST.__objc_arraydata: 0x10
+  __DATA_CONST.__objc_intobj: 0x90
+  __DATA_CONST.__objc_arraydata: 0x30
   __DATA_CONST.__objc_arrayobj: 0x18
-  __DATA_CONST.__auth_got: 0x220
-  __DATA_CONST.__got: 0x240
-  __DATA.__objc_const: 0x14a8
-  __DATA.__objc_selrefs: 0x12a8
-  __DATA.__objc_ivar: 0xb8
+  __DATA_CONST.__objc_dictobj: 0x28
+  __DATA_CONST.__auth_got: 0x230
+  __DATA_CONST.__got: 0x248
+  __DATA.__objc_const: 0x14d8
+  __DATA.__objc_selrefs: 0x12d8
+  __DATA.__objc_ivar: 0xbc
   __DATA.__objc_data: 0x1e0
   __DATA.__data: 0x300
+  __DATA.__bss: 0x30
   - /System/Library/Frameworks/CoreBluetooth.framework/CoreBluetooth
   - /System/Library/Frameworks/CoreFoundation.framework/CoreFoundation
   - /System/Library/Frameworks/CoreGraphics.framework/CoreGraphics

   - /System/Library/Frameworks/Foundation.framework/Foundation
   - /System/Library/Frameworks/QuartzCore.framework/QuartzCore
   - /System/Library/Frameworks/UIKit.framework/UIKit
+  - /System/Library/Frameworks/UniformTypeIdentifiers.framework/UniformTypeIdentifiers
   - /System/Library/PrivateFrameworks/AudioPasscode.framework/AudioPasscode
   - /System/Library/PrivateFrameworks/MobileAsset.framework/MobileAsset
   - /System/Library/PrivateFrameworks/ProxCardKit.framework/ProxCardKit

   - /usr/lib/libMobileGestalt.dylib
   - /usr/lib/libSystem.B.dylib
   - /usr/lib/libobjc.A.dylib
-  Functions: 273
-  Symbols:   1010
-  CStrings:  1265
+  Functions: 285
+  Symbols:   1035
+  CStrings:  1287
 
Symbols:
+ -[RecoverDeviceUIExtensionRemoteViewController recoveryProduct]
+ -[RecoverDeviceUIExtensionRemoteViewController setRecoveryProduct:]
+ GCC_except_table10
+ GCC_except_table101
+ GCC_except_table150
+ GCC_except_table153
+ GCC_except_table7
+ GCC_except_table94
+ OBJC_IVAR_$_RecoverDeviceUIExtensionRemoteViewController._recoveryProduct
+ RecoveryHomeAccessoryName
+ RecoveryHomeAccessoryName.name
+ RecoveryHomeAccessoryName.onceToken
+ RecoveryLocalizedString
+ TryResolveRecoveryProductImages
+ TryResolveRecoveryProductImages.onceToken
+ TryResolveRecoveryProductImages.symbolNamesByProduct
+ _OBJC_CLASS_$_NSConstantDictionary
+ _OBJC_CLASS_$_UTType
+ _OUTLINED_FUNCTION_0
+ _RecoveryHomeAccessoryName
+ _RecoveryLocalizedString
+ _TryResolveRecoveryProductImages
+ ___RecoveryHomeAccessoryName_block_invoke
+ ___TryResolveRecoveryProductImages_block_invoke
+ _dispatch_once
+ _objc_autorelease
+ _objc_msgSend$_typeWithDeviceModelCode:
+ _objc_msgSend$localizedDescription
+ _objc_msgSend$numberWithUnsignedChar:
+ _objc_msgSend$recoveryProduct
+ _objc_msgSend$setRecoveryProduct:
+ _objc_msgSend$stringByReplacingOccurrencesOfString:withString:
- GCC_except_table100
- GCC_except_table148
- GCC_except_table151
- GCC_except_table6
- GCC_except_table8
- GCC_except_table93
- _NeRDExtraDataFromNSData
CStrings:
+ "@HOME_ACCESSORY_NAME@"
+ "B97E01ACA4C94266B87DF4FCE78C0C71.badge.exclamationmark"
+ "B97E01ACA4C94266B87DF4FCE78C0C71.slash"
+ "C"
+ "DEVICE_TYPE_J490"
+ "DEVICE_TYPE_J490_FALLBACK"
+ "Device needing recovery is a %{public}@"
+ "HomeAccessory17,1"
+ "Localizable-J490"
+ "NeRDExtraData{valid_bits=%u, version=%u, is_audio_ttr=%u, recovery_product=%u}"
+ "NeRDSupportsEACS"
+ "TC,V_recoveryProduct"
+ "_recoveryProduct"
+ "_typeWithDeviceModelCode:"
+ "apps.iphone.duo.badge.exclamationmark"
+ "apps.iphone.duo.badge.slash"
+ "eacs"
+ "extra data: %{public}@"
+ "localizedDescription"
+ "numberWithUnsignedChar:"
+ "primary"
+ "recoveryProduct"
+ "setRecoveryProduct:"
+ "stringByReplacingOccurrencesOfString:withString:"
+ "v20@0:8C16"
- "HomePod extra data: %{public}@"
- "Localizable"
- "NeRDExtraData{valid_bits=%u, version=%u, is_audio_ttr=%u}"
```
