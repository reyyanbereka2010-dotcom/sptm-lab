## mlhostd

> `/usr/libexec/mlhostd`

### Sections with Same Size but Changed Content

- `__TEXT.__objc_methlist`
- `__TEXT.__const`
- `__TEXT.__swift5_entry`
- `__TEXT.__constg_swiftt`
- `__TEXT.__swift5_typeref`
- `__TEXT.__swift5_capture`
- `__TEXT.__swift_as_entry`
- `__TEXT.__swift_as_ret`
- `__TEXT.__swift_as_cont`
- `__TEXT.__unwind_info`
- `__TEXT.__eh_frame`
- `__DATA_CONST.__const`
- `__DATA_CONST.__auth_ptr`
- `__DATA.__objc_const`
- `__DATA.__objc_selrefs`
- `__DATA.__objc_data`
- `__DATA.__data`

```diff

-3.9.1.0.0
-  __TEXT.__text: 0x71b28
+3.7.24.0.0
+  __TEXT.__text: 0x7189c
   __TEXT.__auth_stubs: 0x26b0
   __TEXT.__objc_stubs: 0xd20
   __TEXT.__objc_methlist: 0x290

   __TEXT.__objc_methname: 0x1189
   __TEXT.__objc_methtype: 0x53e
   __TEXT.__cstring: 0x938e
-  __TEXT.__oslogstring: 0x30ea
+  __TEXT.__oslogstring: 0x309a
   __TEXT.__swift5_capture: 0x3cc
   __TEXT.__swift_as_entry: 0x74
   __TEXT.__swift_as_ret: 0x44
   __TEXT.__swift_as_cont: 0x130
-  __TEXT.__info_plist: 0x530
+  __TEXT.__info_plist: 0x52e
   __TEXT.__unwind_info: 0xa70
   __TEXT.__eh_frame: 0x15e8
   __DATA_CONST.__const: 0x568a

   - /usr/lib/swift/libswiftsimd.dylib
   Functions: 848
   Symbols:   972
-  CStrings:  1661
+  CStrings:  1660
 
Functions:
~ sub_100030194 : 25540 -> 25516
~ sub_1000366b8 -> sub_1000366a0 : 5152 -> 5136
~ sub_100037ad8 -> sub_100037ab0 : 4896 -> 4888
~ sub_100038f48 -> sub_100038f18 : 7956 -> 7932
~ sub_10003cd58 -> sub_10003cd10 : 13864 -> 13840
~ sub_100040380 -> sub_100040320 : 13392 -> 13368
~ sub_10004667c -> sub_100046604 : 636 -> 624
~ sub_100046be8 -> sub_100046b64 : 4572 -> 4052
CStrings:
- "Task %s is on-demand and cannot be retried, marking DAS task as completed."
```
