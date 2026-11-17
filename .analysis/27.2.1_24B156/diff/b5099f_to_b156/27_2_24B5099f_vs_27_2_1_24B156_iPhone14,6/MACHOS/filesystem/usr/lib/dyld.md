## dyld

> `/usr/lib/dyld`

### Sections with Same Size but Changed Content

- `__TEXT.__cstring`

```diff

   __TEXT.__text: 0x9ee60
   __TEXT.__const: 0x1998
   __TEXT.__cstring: 0x1263d
-  __TEXT.__info_plist: 0x4ed
+  __TEXT.__info_plist: 0x4eb
   __TEXT.__unwind_info: 0x35b8
   __DATA_CONST.__const: 0x5618
   __AUTH_CONST.__const: 0x2760
CStrings:
+ "@(#)VERSION:Darwin Ignition Sequence Version 1.0.0: Tue Oct 13 20:59:49 PDT 2026; root:libignition-64~29988/libignition_core/RELEASE_ARM64E"
+ "Darwin Ignition Sequence Version 1.0.0: Tue Oct 13 20:59:49 PDT 2026; root:libignition-64~29988/libignition_core/RELEASE_ARM64E"
- "@(#)VERSION:Darwin Ignition Sequence Version 1.0.0: Wed Sep 30 20:51:37 PDT 2026; root:libignition-64~29579/libignition_core/RELEASE_ARM64E"
- "Darwin Ignition Sequence Version 1.0.0: Wed Sep 30 20:51:37 PDT 2026; root:libignition-64~29579/libignition_core/RELEASE_ARM64E"
```
