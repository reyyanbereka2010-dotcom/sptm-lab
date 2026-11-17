## iphone14d49dcp_restore.im4p

> `Firmware/dcp/iphone14d49dcp_restore.im4p`

### Sections with Same Size but Changed Content

- `__TEXT.__chain_starts`
- `__DATA._rtk_patchbay`
- `__DATA._rtk_data_uuid`
- `__DATA.__data`
- `__DATA._rtk_power`
- `__DATA._afk_sys_objt`
- `__DATA.__mod_init_func`

```diff

-  __TEXT.__text: 0x23fe00
+  __TEXT.__text: 0x24053c
   __TEXT.__lcxx_override: 0x24
-  __TEXT.__const: 0x80898
-  __TEXT.__cstring: 0x2b5e7
+  __TEXT.__const: 0x808b8
+  __TEXT.__cstring: 0x2b8a3
   __TEXT.__init_offsets: 0x0
   __TEXT.__chain_starts: 0x2c
   __DATA._rtk_patchbay: 0x75a

   __DATA._rtk_page_tables: 0xc0000
   __DATA._rtk_power: 0x3b8
   __DATA._rtk_init_stack: 0x5000
-  __DATA.__const: 0x227d8
+  __DATA.__const: 0x22808
   __DATA._rtk_irq_stack: 0x1000
   __DATA._rtk_exc_stack: 0x1000
   __DATA._rtk_heap: 0x30000

   __DATA._afk_sys_objt: 0x840
   __DATA.__mod_init_func: 0x88
   __DATA._rtk_threads: 0x0
-  __DATA.__zerofill: 0x20360
-  __OS_LOG.__string: 0xc28c
-  Functions: 5491
+  __DATA.__zerofill: 0x20390
+  __OS_LOG.__string: 0xc2f6
+  Functions: 5493
   Symbols:   0
-  CStrings:  5914
+  CStrings:  5925
 
CStrings:
+ " Dont load UPCL in Default Preset with Optimal Observer matrix present"
+ " UPCL not loaded as primary matrix . Saved to calcache"
+ "EAN mode info: accepted blob from iBoot, validMask 0x%llx"
+ "EAN mode info: blob rejected, size %u bytes, external pipe %d, nothing will be restored from EAN"
+ "EAN mode info: curve slot %u (ICC curve loc %u) is table type, discarding the whole blob so mode, preset and user adjustment are lost with it"
+ "EAN mode info: no saved blob, preset and ICC left at their defaults"
+ "EAN mode info: restoring reference preset as %s, validMask 0x%llx"
+ "Late unplug detected, bypassing display reset"
+ "[AFK]Failed to set initial vsyncRate, 0x%08x is not a supported timing"
+ "[AFK]Set initial vsync rate 0x%08x"
+ "initial vsync rate set to 0x%x (16.16 Hz) from saved EAN mode info"
+ "initial vsync rate: setInitialVSyncRate( 0x%x ) failed with 0x%x"
- "IOMFB: power reset in sleep_media\n"
```
