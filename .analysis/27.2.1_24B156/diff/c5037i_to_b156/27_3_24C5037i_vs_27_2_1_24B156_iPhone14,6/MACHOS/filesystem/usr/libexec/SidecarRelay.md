## SidecarRelay

> `/usr/libexec/SidecarRelay`

### Sections with Same Size but Changed Content

- `__TEXT.__const`
- `__TEXT.__cstring`

```diff

-414.1.0.0.0
+412.4.0.0.0
   __TEXT.__text: 0x87b4c
   __TEXT.__auth_stubs: 0x1ce0
   __TEXT.__objc_stubs: 0x1a60

   __TEXT.__cstring: 0x14ed
   __TEXT.__oslogstring: 0x2602
   __TEXT.__swift5_capture: 0x3e64
-  __TEXT.__info_plist: 0x53e
+  __TEXT.__info_plist: 0x53c
   __TEXT.__unwind_info: 0x1d80
   __TEXT.__eh_frame: 0x1068
   __DATA_CONST.__const: 0xc228
CStrings:
+ "412.4"
- "414.1"
```
