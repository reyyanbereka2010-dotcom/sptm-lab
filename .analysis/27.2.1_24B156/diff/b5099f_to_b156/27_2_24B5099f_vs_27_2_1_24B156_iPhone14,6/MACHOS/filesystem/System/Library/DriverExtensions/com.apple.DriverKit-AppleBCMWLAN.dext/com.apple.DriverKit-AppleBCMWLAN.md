## com.apple.DriverKit-AppleBCMWLAN

> `/System/Library/DriverExtensions/com.apple.DriverKit-AppleBCMWLAN.dext/com.apple.DriverKit-AppleBCMWLAN`

### Sections with Same Size but Changed Content

- `__TEXT.__init_offsets`
- `__TEXT.__eh_frame`
- `__DATA_CONST.__const`
- `__DATA.__data`

```diff

-1582.8.0.0.0
-  __TEXT.__text: 0x291d04
+1582.9.0.0.0
+  __TEXT.__text: 0x2920c8
   __TEXT.__auth_stubs: 0x25c0
   __TEXT.__init_offsets: 0x1bc
-  __TEXT.__cstring: 0x834c7
+  __TEXT.__cstring: 0x83612
   __TEXT.__const: 0x7f168
   __TEXT.__oslogstring: 0x1f27
-  __TEXT.__unwind_info: 0x5ff0
+  __TEXT.__unwind_info: 0x5ff8
   __TEXT.__eh_frame: 0x38
   __DATA_CONST.__const: 0x211c0
   __DATA_CONST.__osclassinfo: 0x388

   - /System/DriverKit/System/Library/PrivateFrameworks/IOFileValidation.framework/IOFileValidation
   - /System/DriverKit/System/Library/PrivateFrameworks/OLYHALDriverKit.framework/OLYHALDriverKit
   - /System/DriverKit/usr/lib/libc++.dylib
-  Functions: 14198
+  Functions: 14201
   Symbols:   12073
-  CStrings:  13143
+  CStrings:  13148
 
CStrings:
+ "\"AppleBCMWLANV3_driverkit-1582.9\""
+ "AppleBCMWLANV3_driverkit-1582.9"
+ "Oct  3 2026 15:40:08"
+ "[dk] %s@%d:ERROR: NAN attribute header runs past the end of the attribute list\n"
+ "[dk] %s@%d:ERROR: NAN attribute length %u exceeds the remaining attribute list\n"
+ "[dk] %s@%d:ERROR: NAN shared key descriptor body %u too short, minimum %u\n"
+ "[dk] %s@%d:ERROR: NAN shared key descriptor key data length %u exceeds body %u\n"
+ "af/link timeout"
- "\"AppleBCMWLANV3_driverkit-1582.8\""
- "AppleBCMWLANV3_driverkit-1582.8"
- "Sep 26 2026 03:37:36"
```
