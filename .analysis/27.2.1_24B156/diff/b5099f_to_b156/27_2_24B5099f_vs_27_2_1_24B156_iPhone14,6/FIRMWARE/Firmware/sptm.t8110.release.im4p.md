## sptm.t8110.release.im4p

> `Firmware/sptm.t8110.release.im4p`

### Sections with Same Size but Changed Content

- `__DATA_CONST.__const`
- `__LATE_CONST.__late_const`

```diff

-820.40.23.0.0
-  __TEXT.__cstring: 0x151be
+820.40.24.0.0
+  __TEXT.__cstring: 0x15276
   __TEXT.__const: 0xa74
   __TEXT.__binname: 0x40
   __TEXT.__chain_starts: 0x14
   __DATA_CONST.__const: 0x7b00
   __LATE_CONST.__late_const: 0x70840
-  __TEXT_EXEC.__text: 0x5c394
+  __TEXT_EXEC.__text: 0x5c968
   __TEXT_EXEC.__exc: 0x2000
   __LAST.__pinst: 0xc
   __DATA.__data: 0xf

   __BOOTDATA.__data: 0x18000
   Functions: 388
   Symbols:   1
-  CStrings:  2470
+  CStrings:  2473
 
Functions:
~ sub_fffffff0270b9410 : 996 -> 1648
~ sub_fffffff0270bddc0 -> sub_fffffff0270be04c : 248 -> 256
~ sub_fffffff0270c50c4 -> sub_fffffff0270c5358 : 5644 -> 6016
~ sub_fffffff0270c69bc -> sub_fffffff0270c6dc4 : 2724 -> 3168
~ sub_fffffff0270cb45c -> sub_fffffff0270cba20 : 3764 -> 3772
~ sub_fffffff0270cc310 -> sub_fffffff0270cc8dc : 13504 -> 13512
~ sub_fffffff0270f4350 -> sub_fffffff0270f4924 : 80 -> 76
CStrings:
+ "%s: dart %p (%s:%u): Inconsistent unganged clock protection configuration"
+ "(&dart_gapf_ungang_map[state->gapf_ungang_map_index].lock)"
+ "SPTM-820.40.24|2026-10-03:14:50:35.671934|"
+ "sptm_t8110dart_skip_disable_clock_protection_write"
- "SPTM-820.40.23|2026-09-27:19:59:11.633384|"
```
