## agx_a000

> `Firmware/agx/armfw_g14p.im4p/agx_a000`

### Sections with Same Size but Changed Content

- `__TEXT.__cstring`
- `__TEXT._rtk_patchbay`
- `__DATA.__data`
- `__DATA.__const`
- `__DATA._rtk_mtab`
- `__DATA.__mod_init_func`

```diff

-  __TEXT.__text: 0x47ef8
-  __TEXT.__gxf_code: 0x10c8
+  __TEXT.__text: 0x47f7c
+  __TEXT.__gxf_code: 0x1054
   __TEXT.__gxf_code_pad: 0x0
   __TEXT.__gxf_shr_code: 0x560
-  __TEXT.__const: 0x1e84
+  __TEXT.__const: 0x1e9c
   __TEXT.__cstring: 0x20a7
   __TEXT._rtk_patchbay: 0x231
   __TEXT._rtk_tunables: 0x5b0
Functions:
~ __rtk_arm_start_bootstrap_area : 1888 -> 1868
~ sub_ffffff80000398a0 -> sub_ffffff800003988c : 648 -> 652
~ sub_ffffff800004274c -> sub_ffffff800004273c : 436 -> 472
~ sub_ffffff8000042900 -> sub_ffffff8000042914 : 428 -> 540
CStrings:
+ "Oct 13 2026 20:58:43"
- "Aug 13 2026 21:27:29"
```
