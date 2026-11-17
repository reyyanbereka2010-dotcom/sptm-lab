## watchlistd

> `/System/Library/PrivateFrameworks/WatchListKit.framework/Support/watchlistd`

### Sections with Same Size but Changed Content

- `__TEXT.__objc_methlist`
- `__TEXT.__gcc_except_tab`
- `__TEXT.__unwind_info`
- `__DATA_CONST.__const`
- `__DATA_CONST.__cfstring`
- `__DATA_CONST.__objc_intobj`
- `__DATA.__objc_const`
- `__DATA.__objc_selrefs`
- `__DATA.__objc_data`
- `__DATA.__data`

```diff

-952.20.2.0.0
-  __TEXT.__text: 0x29220
+952.10.8.0.0
+  __TEXT.__text: 0x29244
   __TEXT.__auth_stubs: 0x930
   __TEXT.__objc_stubs: 0x5460
   __TEXT.__objc_methlist: 0x2684

   __TEXT.__objc_methname: 0x6132
   __TEXT.__const: 0x130
   __TEXT.__gcc_except_tab: 0xd40
-  __TEXT.__info_plist: 0x415
+  __TEXT.__info_plist: 0x40b
   __TEXT.__unwind_info: 0xb58
   __DATA_CONST.__const: 0x1368
   __DATA_CONST.__cfstring: 0x3c60

   __DATA_CONST.__objc_arraydata: 0x8
   __DATA_CONST.__objc_arrayobj: 0x18
   __DATA_CONST.__auth_got: 0x4a8
-  __DATA_CONST.__got: 0x5a8
+  __DATA_CONST.__got: 0x5b0
   __DATA.__objc_const: 0x4df8
   __DATA.__objc_selrefs: 0x1c90
   __DATA.__objc_ivar: 0x27c

   - /usr/lib/libSystem.B.dylib
   - /usr/lib/libobjc.A.dylib
   Functions: 905
-  Symbols:   2583
+  Symbols:   2584
   CStrings:  1992
 
Symbols:
+ _AMSErrorDomain
+ _WLKHTTPStatusCodeForAMSError
- _WLKHTTPStatusCodeForError
Functions:
~ -[WLDPlaybackManager _handleReportingError:forSummary:] : 308 -> 344
```
