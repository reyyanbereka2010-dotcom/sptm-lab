## aopfw-iphone14caop.RELEASE.im4p

> `Firmware/AOP/aopfw-iphone14caop.RELEASE.im4p`

### Sections with Same Size but Changed Content

- `__TEXT.__chain_starts`
- `__DATA.__const`
- `__DATA._rtk_mtab`
- `__DATA._rtk_patchbay`
- `__DATA.__version`
- `__DATA._spu_service`
- `__DATA._spu_endpoint`
- `__DATA._rtk_power`
- `__DATA.__mod_init_func`
- `__ETEXT.__const`
- `__CMA.__cma_log_string`

```diff

-  __TEXT.__text: 0xdc43c
-  __TEXT.__const: 0x111a8
-  __TEXT.__cstring: 0x13988
+  __TEXT.__text: 0xdc524
+  __TEXT.__const: 0x111a0
+  __TEXT.__cstring: 0x13994
   __TEXT.__init_offsets: 0x0
   __TEXT.__chain_starts: 0x28
   __DATA._rtk_boot: 0x3000

   __DATA._rtk_ext_stack: 0x1800
   __DATA._rtk_heap: 0x32710
   __DATA.__const: 0x102e8
-  __DATA.__data: 0x5b00
+  __DATA.__data: 0x5af8
   __DATA._rtk_mtab: 0x818
   __DATA._rtk_patchbay: 0x372
   __DATA.__version: 0x8

   __DATA._rtk_threads: 0x0
   __DATA._spu_exts: 0x0
   __DATA.__constructor: 0x0
-  __DATA.__zerofill: 0x9bc40
-  __ETEXT.__text: 0x20b84
-  __ETEXT.__StaticInit: 0xbfc4
+  __DATA.__zerofill: 0x9c580
+  __ETEXT.__text: 0x20b98
+  __ETEXT.__StaticInit: 0xbfcc
   __ETEXT.__const: 0xa97
   __EDATA.__data: 0x1cc0
   __EDATA.__const: 0x0
-  __OS_LOG.__string: 0xee0d
+  __OS_LOG.__string: 0xee3b
   __MISC.__apf_list: 0x90
   __CMA.__cma_log_string: 0x3a20
-  Functions: 3234
+  Functions: 3235
   Symbols:   0
-  CStrings:  2756
+  CStrings:  2758
 
CStrings:
+ "14:44:13"
+ "22:20:47"
+ "AppleSPUFirmware-2444.42.1~27"
+ "Oct  3 2026"
+ "Oct  7 2026"
+ "[AUD] RTKitAudioFramework v610.1 ('%s' built %s %s) ready!! {%zu nodes}"
+ "[OIS][%d] Sample[%hhu]: t=%llu, q=[ %f %f %f %f ], r=[ %f %f %f ]"
+ "[OIS][%d] q=1 for %u samples, ended t=%llu"
- "13:18:19"
- "14:39:17"
- "AppleSPUFirmware-2444.2.1~120"
- "Aug  8 2026"
- "[AUD] RTKitAudioFramework v601.41 ('%s' built %s %s) ready!! {%zu nodes}"
- "[OIS][%d] Sample[%hhu]: q = [ %f %f %f %f ], r = [ %f %f %f ]"
```
