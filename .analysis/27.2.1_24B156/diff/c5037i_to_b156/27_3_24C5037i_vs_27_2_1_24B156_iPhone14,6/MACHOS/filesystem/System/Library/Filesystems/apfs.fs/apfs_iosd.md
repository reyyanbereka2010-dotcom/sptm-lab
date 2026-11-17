## apfs_iosd

> `/System/Library/Filesystems/apfs.fs/apfs_iosd`

### Sections with Same Size but Changed Content

- `__TEXT.__unwind_info`
- `__DATA_CONST.__const`
- `__DATA_CONST.__cfstring`
- `__DATA.__data`

```diff

-3288.60.7.0.0
-  __TEXT.__text: 0x3424c
+3288.42.1.0.0
+  __TEXT.__text: 0x34210
   __TEXT.__auth_stubs: 0xaa0
-  __TEXT.__cstring: 0x682f
+  __TEXT.__cstring: 0x67dd
   __TEXT.__const: 0x350
   __TEXT.__oslogstring: 0x13e0
   __TEXT.__unwind_info: 0x660

   - /usr/lib/libutil.dylib
   Functions: 564
   Symbols:   198
-  CStrings:  756
+  CStrings:  755
 
Functions:
~ sub_1000164b0 : 36 -> 32
~ sub_100017684 -> sub_100017680 : 508 -> 512
~ sub_100029a48 : 3928 -> 3868
CStrings:
- "%s:%d: %s error: chunk info index %u out of range for cib %u chunk info count %u\n"
```
