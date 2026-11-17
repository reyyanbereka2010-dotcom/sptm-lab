## hangtracerd

> `/usr/libexec/hangtracerd`

### Sections with Same Size but Changed Content

- `__TEXT.__objc_methlist`
- `__TEXT.__unwind_info`
- `__DATA_CONST.__const`
- `__DATA_CONST.__cfstring`
- `__DATA_CONST.__objc_intobj`
- `__DATA.__objc_const`
- `__DATA.__objc_selrefs`
- `__DATA.__data`

```diff

 430.0.0.0.0
-  __TEXT.__text: 0x37844
+  __TEXT.__text: 0x37864
   __TEXT.__auth_stubs: 0xfb0
   __TEXT.__objc_stubs: 0x5d00
   __TEXT.__objc_methlist: 0x28a4
-  __TEXT.__const: 0x400
+  __TEXT.__const: 0x430
   __TEXT.__cstring: 0x4dde
   __TEXT.__objc_methname: 0x9c9a
   __TEXT.__objc_classname: 0x37d
   __TEXT.__objc_methtype: 0x1355
   __TEXT.__gcc_except_tab: 0x450
   __TEXT.__oslogstring: 0x69bc
-  __TEXT.__info_plist: 0x3c6
+  __TEXT.__info_plist: 0x3ca
   __TEXT.__unwind_info: 0xbf0
   __DATA_CONST.__const: 0x2260
   __DATA_CONST.__cfstring: 0x6560
Functions:
~ sub_1000116e4 : 8984 -> 9016
```
