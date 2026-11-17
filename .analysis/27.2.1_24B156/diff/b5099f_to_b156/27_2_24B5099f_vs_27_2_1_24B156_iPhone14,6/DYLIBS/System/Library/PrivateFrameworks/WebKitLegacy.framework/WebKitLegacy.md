## WebKitLegacy

> `/System/Library/PrivateFrameworks/WebKitLegacy.framework/WebKitLegacy`

```diff

-625.2.7.1.0
-  __TEXT.__text: 0x164e90
+625.2.8.10.7
+  __TEXT.__text: 0x164ffc
   __TEXT.__objc_methlist: 0xf5e8
   __TEXT.__const: 0x294
   __TEXT.__getClass_cstr: 0x12
   __TEXT.__dlsym_cstr: 0x39
-  __TEXT.__gcc_except_tab: 0x131bc
-  __TEXT.__cstring: 0x1c8e0
+  __TEXT.__gcc_except_tab: 0x131c0
+  __TEXT.__cstring: 0x1c9db
   __TEXT.__oslogstring: 0x14a
   __TEXT.__unwind_info: 0x9550
   __TEXT.__eh_frame: 0x80

   __DATA_CONST.__objc_arraydata: 0x30
   __DATA_CONST.__got: 0x1018
   __AUTH_CONST.__const: 0x5370
-  __AUTH_CONST.__cfstring: 0xf600
+  __AUTH_CONST.__cfstring: 0xf680
   __AUTH_CONST.__objc_const: 0xfe60
   __AUTH_CONST.__weak_auth_got: 0x10
   __AUTH_CONST.__objc_intobj: 0x2d0
   __AUTH_CONST.__objc_dictobj: 0x28
   __AUTH_CONST.__objc_arrayobj: 0x18
-  __AUTH_CONST.__auth_got: 0x46c0
+  __AUTH_CONST.__auth_got: 0x46c8
   __AUTH_CONST.__auth_ptr: 0x0
   __AUTH.__objc_data: 0x2490
   __AUTH.__data: 0x38

   - /usr/lib/libobjc.A.dylib
   - /usr/lib/libsqlite3.dylib
   Functions: 7314
-  Symbols:   13060
-  CStrings:  2306
+  Symbols:   13061
+  CStrings:  2310
 
Symbols:
+ __ZN7WebCore24DeprecatedGlobalSettings37setMediaResourceLoadTimeoutForTestingEj
+ __ZNK7WebCore21SerializedScriptValue5cloneEv
- _objc_release_x28
Functions:
~ __ZN27WebBroadcastChannelRegistry11postMessageERKN7WebCore25PartitionedSecurityOriginERKN3WTF6StringENS4_23ObjectIdentifierGenericINS0_30BroadcastChannelIdentifierTypeENS4_38ObjectIdentifierThreadSafeAccessTraitsIyEEyEEONS4_3RefINS0_21SerializedScriptValueENS4_12RawPtrTraitsISE_EENS4_21DefaultRefDerefTraitsISE_EEEEONS4_17CompletionHandlerIFvvEEE : 748 -> 952
~ +[WebPreferences initialize] : 13028 -> 13044
~ +[WebPreferences(WebPrivateInternalFeatures) _internalFeatures] : 14664 -> 14788
~ -[WebView(WebViewInternalPreferencesChangedGenerated) _preferencesChangedGenerated:] : 23948 -> 23968
CStrings:
+ "Media Resource Load Timeout For Testing"
+ "MediaResourceLoadTimeoutForTesting"
+ "Test override for the timeout applied to each media resource load serviced by WebKit, in milliseconds (0 means use production default)"
+ "WebKitMediaResourceLoadTimeoutForTesting"
```
