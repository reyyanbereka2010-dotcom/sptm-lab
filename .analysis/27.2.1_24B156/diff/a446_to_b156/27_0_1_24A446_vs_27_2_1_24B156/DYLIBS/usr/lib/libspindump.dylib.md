## libspindump.dylib

> `/usr/lib/libspindump.dylib`

```diff

-448.0.0.0.0
-  __TEXT.__text: 0x3918
+453.1.0.0.0
+  __TEXT.__text: 0x3a4c
   __TEXT.__const: 0xb8
-  __TEXT.__oslogstring: 0xd3e
-  __TEXT.__cstring: 0x4da
+  __TEXT.__oslogstring: 0xde2
+  __TEXT.__cstring: 0x524
   __TEXT.__unwind_info: 0x138
   __TEXT.__objc_stubs: 0x0
   __TEXT.__auth_stubs: 0x0
   __TEXT.__objc_methname: 0x0
   __DATA_CONST.__const: 0xb0
   __DATA_CONST.__objc_imageinfo: 0x8
-  __DATA_CONST.__objc_selrefs: 0x38
+  __DATA_CONST.__objc_selrefs: 0x40
   __DATA_CONST.__got: 0x0
   __AUTH_CONST.__const: 0xe0
   __AUTH_CONST.__cfstring: 0x40
-  __AUTH_CONST.__auth_got: 0x248
+  __AUTH_CONST.__auth_got: 0x270
   __AUTH_CONST.__auth_ptr: 0x0
   __DATA.__crash_info: 0x148
-  __DATA.__bss: 0xf8
+  __DATA.__bss: 0x108
   __DATA_DIRTY.__bss: 0x238
   - /System/Library/Frameworks/CoreFoundation.framework/CoreFoundation
   - /System/Library/Frameworks/Foundation.framework/Foundation
   - /System/Library/PrivateFrameworks/CoreAnalytics.framework/CoreAnalytics
   - /usr/lib/libSystem.B.dylib
   - /usr/lib/libobjc.A.dylib
-  Functions: 87
-  Symbols:   174
-  CStrings:  121
+  Functions: 88
+  Symbols:   183
+  CStrings:  123
 
Symbols:
+ _OBJC_CLASS_$_NSNumber
+ _SPStringFromInfoDictionaryValue
+ _gActionCountSinceLastSignpost
+ _gHIDEventCountSinceLastSignpost
+ _objc_autoreleaseReturnValue
+ _objc_opt_class
+ _objc_opt_isKindOfClass
+ _objc_release_x27
+ _objc_retain
Functions:
~ _SPCheckHIDResponseTime2 : 2588 -> 2696
~ ___SPSubmitHIDTelemetry_block_invoke : 732 -> 784
+ _SPStringFromInfoDictionaryValue
CStrings:
+ "%{public, signpost.description:begin_time}llu %{public, signpost.description:end_time}llu hidEventCountSinceLastSignpost=%{public,name=hidEventCountSinceLastSignpost}llu userActionCountSinceLastSignpost=%{public,name=userActionCountSinceLastSignpost}llu"
+ "hid_event_count_since_last_signpost"
+ "user_action_count_since_last_signpost"
- "%{public, signpost.description:begin_time}llu %{public, signpost.description:end_time}llu"
```
