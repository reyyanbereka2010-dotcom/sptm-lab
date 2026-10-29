## Diagnostic-8340

> `/Applications/DiagnosticsService.app/PlugIns/Diagnostic-8340.appex/Diagnostic-8340`

### Sections with Same Size but Changed Content

- `__TEXT.__objc_methlist`
- `__DATA_CONST.__objc_classlist`
- `__DATA_CONST.__objc_catlist`
- `__DATA_CONST.__objc_protolist`
- `__DATA.__objc_const`
- `__DATA.__objc_ivar`
- `__DATA.__objc_data`

```diff

-1307.2.4.0.0
-  __TEXT.__text: 0xb854
-  __TEXT.__auth_stubs: 0x8c0
-  __TEXT.__objc_stubs: 0x860
+1307.40.64.0.0
+  __TEXT.__text: 0x309c
+  __TEXT.__auth_stubs: 0x360
+  __TEXT.__objc_stubs: 0x5c0
   __TEXT.__objc_methlist: 0x2fc
-  __TEXT.__const: 0x110
-  __TEXT.__gcc_except_tab: 0x2b4
-  __TEXT.__oslogstring: 0xb85
-  __TEXT.__cstring: 0x1cda
+  __TEXT.__const: 0x70
+  __TEXT.__oslogstring: 0x4dc
+  __TEXT.__cstring: 0x57a
   __TEXT.__objc_classname: 0x4e
-  __TEXT.__objc_methname: 0x9f4
+  __TEXT.__objc_methname: 0x8c7
   __TEXT.__objc_methtype: 0x147
-  __TEXT.__unwind_info: 0x228
-  __DATA_CONST.__const: 0x178
-  __DATA_CONST.__cfstring: 0x1080
+  __TEXT.__unwind_info: 0xf8
+  __DATA_CONST.__const: 0x40
+  __DATA_CONST.__cfstring: 0x3c0
   __DATA_CONST.__objc_classlist: 0x10
   __DATA_CONST.__objc_catlist: 0x8
   __DATA_CONST.__objc_protolist: 0x10
   __DATA_CONST.__objc_imageinfo: 0x8
-  __DATA_CONST.__objc_intobj: 0x198
-  __DATA_CONST.__auth_got: 0x470
-  __DATA_CONST.__got: 0x138
-  __DATA_CONST.__auth_ptr: 0x10
+  __DATA_CONST.__objc_intobj: 0x60
+  __DATA_CONST.__auth_got: 0x1b8
+  __DATA_CONST.__got: 0x98
   __DATA.__objc_const: 0x560
-  __DATA.__objc_selrefs: 0x330
+  __DATA.__objc_selrefs: 0x2d8
   __DATA.__objc_ivar: 0x34
   __DATA.__objc_data: 0xa0
-  __DATA.__data: 0x180
-  __DATA.__common: 0x20
-  __DATA.__bss: 0x48
-  - /System/Library/Frameworks/CFNetwork.framework/CFNetwork
+  __DATA.__data: 0xc0
+  __DATA.__common: 0x10
+  __DATA.__bss: 0x10
   - /System/Library/Frameworks/CoreFoundation.framework/CoreFoundation
   - /System/Library/Frameworks/Foundation.framework/Foundation
   - /System/Library/Frameworks/IOKit.framework/Versions/A/IOKit

   - /usr/lib/libauthinstall.dylib
   - /usr/lib/libobjc.A.dylib
   - /usr/lib/updaters/libSavageUpdater_iOS.dylib
-  Functions: 308
-  Symbols:   208
+  Functions: 97
+  Symbols:   96
   CStrings:  0
 
Symbols:
- _AMAuthInstallApImg4SetSepNonce
- _AMAuthInstallSetSigningServerURL
- _AMFDRSealingMapGetFDRDataVersionForDevice
- _AMSupportCopyHexStringFromData
- _AMSupportCreateSetFromCFIndexArray
- _AMSupportHttpCopyProxySettings
- _AMSupportHttpSendSync
- _AMSupportLogDumpMemory
- _AMSupportLogInternal
- _AMSupportLogSetHandler
- _CFDataCreate
- _CFDataCreateCopy
- _CFDataCreateWithBytesNoCopy
- _CFDataGetBytePtr
- _CFDataGetBytes
- _CFDataGetLength
- _CFDataGetTypeID
- _CFDictionaryAddValue
- _CFDictionaryApplyFunction
- _CFDictionaryContainsKey
- _CFDictionaryCreateCopy
- _CFDictionaryCreateMutable
- _CFDictionaryGetTypeID
- _CFDictionaryGetValue
- _CFDictionarySetValue
- _CFErrorCreate
- _CFGetTypeID
- _CFHTTPMessageCopyAllHeaderFields
- _CFHTTPMessageCreateRequest
- _CFHTTPMessageSetBody
- _CFHTTPMessageSetHeaderFieldValue
- _CFNumberCreate
- _CFPropertyListCreateData
- _CFPropertyListCreateWithData
- _CFRelease
- _CFRetain
- _CFStringAppend
- _CFStringCompare
- _CFStringCreateMutable
- _CFStringCreateMutableCopy
- _CFStringCreateWithFormat
- _CFStringGetCStringPtr
- _CFStringGetTypeID
- _CFURLCreateWithString
- _CFUUIDCreate
- _CFUUIDCreateString
- _HSCGetPearlNonce
- _HSCSecurePairPearl
- _HSCSecurePairPearlWithProxy
- _IOConnectCallMethod
- _IORegistryEntryCreateCFProperty
- _IORegistryEntryFromPath
- _OBJC_CLASS_$_CRPearlController
- _OBJC_CLASS_$_CRPersonalizationManager
- _OBJC_CLASS_$_CRPreflightController
- _OBJC_CLASS_$_NSNumber
- _SavageUpdaterCreate
- _SavageUpdaterExecCommand
- _SavageUpdaterIsDone
- __Block_object_dispose
- __NSConcreteStackBlock
- __Unwind_Resume
- ___chkstk_darwin
- ___memcpy_chk
- ___objc_personality_v0
- ___stdoutp
- __logHandler
- _bzero
- _ccder_blob_decode_len
- _ccder_blob_decode_range
- _ccder_blob_decode_sequence_tl
- _ccder_blob_decode_tag
- _ccder_blob_decode_tl
- _ccder_blob_encode_body
- _ccder_blob_encode_tl
- _ccder_sizeof
- _ccdigest
- _ccsha384_di
- _dispatch_queue_create
- _dispatch_sync
- _fwrite
- _kAMSupportHttpOptionDisableSSLValidation
- _kAMSupportHttpOptionMaxAttempts
- _kAMSupportHttpOptionSocksProxySettings
- _kAMSupportHttpOptionTimeout
- _kAMSupportHttpOptionValidResponses
- _kCFAllocatorMalloc
- _kCFBooleanFalse
- _kCFBooleanTrue
- _kCFErrorLocalizedDescriptionKey
- _kCFHTTPVersion1_1
- _kCFNull
- _kCFTypeDictionaryKeyCallBacks
- _kCFTypeDictionaryValueCallBacks
- _malloc
- _malloc_type_calloc
- _malloc_type_malloc
- _memcmp
- _memmove
- _memset_s
- _objc_autoreleasePoolPop
- _objc_autoreleasePoolPush
- _objc_release_x10
- _objc_release_x26
- _objc_release_x9
- _objc_retain
- _objc_retainBlock
- _os_unfair_lock_lock
- _os_unfair_lock_unlock
- _pearlSeaCookieHandleMessage
- _qsort
- _syslog
```
