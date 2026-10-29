## Diagnostic-8268

> `/Applications/DiagnosticsService.app/PlugIns/Diagnostic-8268.appex/Diagnostic-8268`

### Sections with Same Size but Changed Content

- `__TEXT.__objc_methlist`
- `__DATA_CONST.__objc_classlist`
- `__DATA_CONST.__objc_protolist`
- `__DATA.__objc_const`
- `__DATA.__objc_data`

```diff

-1307.2.4.0.0
-  __TEXT.__text: 0xb188
-  __TEXT.__auth_stubs: 0x7d0
-  __TEXT.__objc_stubs: 0x840
+1307.40.64.0.0
+  __TEXT.__text: 0x2f5c
+  __TEXT.__auth_stubs: 0x350
+  __TEXT.__objc_stubs: 0x480
   __TEXT.__objc_methlist: 0x2a4
-  __TEXT.__const: 0x100
-  __TEXT.__oslogstring: 0x984
-  __TEXT.__cstring: 0x1d1b
+  __TEXT.__const: 0x78
+  __TEXT.__oslogstring: 0x3e6
+  __TEXT.__cstring: 0x6ae
   __TEXT.__objc_classname: 0x4c
-  __TEXT.__objc_methname: 0x85f
+  __TEXT.__objc_methname: 0x6bd
   __TEXT.__objc_methtype: 0x1a3
-  __TEXT.__unwind_info: 0x230
-  __DATA_CONST.__const: 0x150
-  __DATA_CONST.__cfstring: 0x10a0
+  __TEXT.__unwind_info: 0xf0
+  __DATA_CONST.__const: 0x40
+  __DATA_CONST.__cfstring: 0x3c0
   __DATA_CONST.__objc_classlist: 0x10
   __DATA_CONST.__objc_protolist: 0x18
   __DATA_CONST.__objc_imageinfo: 0x8
-  __DATA_CONST.__objc_intobj: 0x138
-  __DATA_CONST.__auth_got: 0x3f0
-  __DATA_CONST.__got: 0x140
-  __DATA_CONST.__auth_ptr: 0x10
+  __DATA_CONST.__objc_intobj: 0x30
+  __DATA_CONST.__auth_got: 0x1b0
+  __DATA_CONST.__got: 0xa0
   __DATA.__objc_const: 0x4d8
-  __DATA.__objc_selrefs: 0x2e0
+  __DATA.__objc_selrefs: 0x248
   __DATA.__objc_ivar: 0x24
   __DATA.__objc_data: 0xa0
-  __DATA.__data: 0x1e0
-  __DATA.__common: 0x20
-  __DATA.__bss: 0x48
-  - /System/Library/Frameworks/CFNetwork.framework/CFNetwork
+  __DATA.__data: 0x120
+  __DATA.__common: 0x10
+  __DATA.__bss: 0x18
   - /System/Library/Frameworks/CoreFoundation.framework/CoreFoundation
   - /System/Library/Frameworks/Foundation.framework/Foundation
   - /System/Library/Frameworks/IOKit.framework/Versions/A/IOKit

   - /usr/lib/libamsupport.dylib
   - /usr/lib/libauthinstall.dylib
   - /usr/lib/libobjc.A.dylib
-  Functions: 296
-  Symbols:   192
+  Functions: 90
+  Symbols:   90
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
- _CFStringGetTypeID
- _CFUUIDCreate
- _CFUUIDCreateString
- _HSCGetMesaNonce
- _HSCSecureProvisionMesaWithUID
- _HSCSecureProvisionMesaWithUIDProxy
- _IOConnectCallMethod
- _IORegistryEntryCreateCFProperty
- _IORegistryEntryFromPath
- _OBJC_CLASS_$_CRPersonalizationManager
- _OBJC_CLASS_$_CRPreflightController
- _OBJC_CLASS_$_NSNumber
- __NSConcreteStackBlock
- ___chkstk_darwin
- ___memcpy_chk
- ___osLogPearlLib
- ___osLogPearlLibTrace
- ___stdoutp
- __logHandler
- _bzero
- _calloc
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
- _cleanIOServiceConnection
- _dispatch_queue_create
- _dispatch_sync
- _fprintf
- _initializeIOServiceConnectionWithNameAndType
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
- _kIOMasterPortDefault
- _malloc
- _malloc_type_calloc
- _memcmp
- _memcpy
- _memset_s
- _objc_release
- _objc_retainBlock
- _pearlSeaCookieHandleMessage
- _performCommand
- _qsort
- _syslog
```
