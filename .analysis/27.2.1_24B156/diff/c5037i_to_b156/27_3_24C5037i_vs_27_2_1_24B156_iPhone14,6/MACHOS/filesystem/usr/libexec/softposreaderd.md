## softposreaderd

> `/usr/libexec/softposreaderd`

### Sections with Same Size but Changed Content

- `__TEXT.__objc_methlist`
- `__TEXT.__const`
- `__TEXT.__swift5_typeref`
- `__TEXT.__cstring`
- `__TEXT.__swift5_entry`
- `__TEXT.__constg_swiftt`
- `__TEXT.__swift5_proto`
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

-52.2.0.0.0
-  __TEXT.__text: 0x41d010
+51.5.0.0.0
+  __TEXT.__text: 0x41cc68
   __TEXT.__auth_stubs: 0x42c0
   __TEXT.__objc_stubs: 0x2080
   __TEXT.__objc_methlist: 0xe7c

   __TEXT.__swift5_typeref: 0x24cc
   __TEXT.__cstring: 0x11b7b
   __TEXT.__objc_methtype: 0x1525
-  __TEXT.__oslogstring: 0xd17e
+  __TEXT.__oslogstring: 0xd11e
   __TEXT.__swift5_entry: 0x8
   __TEXT.__constg_swiftt: 0x7984
   __TEXT.__swift5_proto: 0xcdc

   __TEXT.__swift_as_ret: 0x18c
   __TEXT.__swift_as_cont: 0x3bc
   __TEXT.__swift5_protos: 0x138
-  __TEXT.__info_plist: 0x540
+  __TEXT.__info_plist: 0x536
   __TEXT.__unwind_info: 0x4e80
   __TEXT.__eh_frame: 0xcbd8
   __DATA_CONST.__const: 0x18198

   - /usr/lib/swift/libswiftsimd.dylib
   Functions: 6171
   Symbols:   1692
-  CStrings:  3609
+  CStrings:  3606
 
Functions:
~ sub_10006cc08 : 16228 -> 15964
~ sub_1000d6e38 -> sub_1000d6d30 : 440 -> 596
~ sub_100133d4c -> sub_100133ce0 : 360 -> 324
~ sub_100145460 -> sub_1001453d0 : 5564 -> 5208
~ sub_1001cd5e4 -> sub_1001cd3f0 : 5408 -> 5008
~ sub_100242fd0 -> sub_100242c4c : 5664 -> 5628
CStrings:
- "Error validating time token: %@"
- "NFC antenna is not present"
- "NFC hardware not supported"
```
