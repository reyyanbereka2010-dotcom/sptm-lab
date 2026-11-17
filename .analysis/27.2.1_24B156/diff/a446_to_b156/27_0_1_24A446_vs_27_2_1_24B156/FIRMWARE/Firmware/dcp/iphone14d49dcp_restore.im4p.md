## iphone14d49dcp_restore.im4p

> `Firmware/dcp/iphone14d49dcp_restore.im4p`

### Sections with Same Size but Changed Content

- `__TEXT.__chain_starts`
- `__DATA._rtk_patchbay`
- `__DATA._rtk_data_uuid`
- `__DATA._rtk_mtab`
- `__DATA.__constructor`
- `__DATA.__data`
- `__DATA._rtk_power`
- `__DATA.__mod_init_func`

```diff

-  __TEXT.__text: 0x23fe44
+  __TEXT.__text: 0x24053c
   __TEXT.__lcxx_override: 0x24
-  __TEXT.__const: 0x80868
-  __TEXT.__cstring: 0x2b456
+  __TEXT.__const: 0x808b8
+  __TEXT.__cstring: 0x2b8a3
   __TEXT.__init_offsets: 0x0
   __TEXT.__chain_starts: 0x2c
   __DATA._rtk_patchbay: 0x75a

   __DATA._rtk_page_tables: 0xc0000
   __DATA._rtk_power: 0x3b8
   __DATA._rtk_init_stack: 0x5000
-  __DATA.__const: 0x22770
+  __DATA.__const: 0x22808
   __DATA._rtk_irq_stack: 0x1000
   __DATA._rtk_exc_stack: 0x1000
   __DATA._rtk_heap: 0x30000

   __DATA.__afk_obj_num: 0x210
   __DATA.__gxf_data: 0x10
   __DATA._rtk_tunables: 0x5b0
-  __DATA._afk_sys_objt: 0x830
+  __DATA._afk_sys_objt: 0x840
   __DATA.__mod_init_func: 0x88
   __DATA._rtk_threads: 0x0
-  __DATA.__zerofill: 0x20320
-  __OS_LOG.__string: 0xc26b
-  Functions: 5485
+  __DATA.__zerofill: 0x20390
+  __OS_LOG.__string: 0xc2f6
+  Functions: 5493
   Symbols:   0
-  CStrings:  5903
+  CStrings:  5925
 
CStrings:
+ " Dont load UPCL in Default Preset with Optimal Observer matrix present"
+ " UPCL not loaded as primary matrix . Saved to calcache"
+ "%s: remote pipe never reached link check (status %u after %u ms); disabling sync pipe mode\n"
+ "%s: startThread failed 0x%x"
+ "%s: waiting for remote pipe link check, timeout %u ms\n"
+ "A491_callback__"
+ "A492_callback__"
+ "A494_callback__"
+ "A500_callback__"
+ "ASSERT!%s:%d Invalid Unit number"
+ "DCPI2CBase"
+ "EAN mode info: accepted blob from iBoot, validMask 0x%llx"
+ "EAN mode info: blob rejected, size %u bytes, external pipe %d, nothing will be restored from EAN"
+ "EAN mode info: curve slot %u (ICC curve loc %u) is table type, discarding the whole blob so mode, preset and user adjustment are lost with it"
+ "EAN mode info: no saved blob, preset and ICC left at their defaults"
+ "EAN mode info: restoring reference preset as %s, validMask 0x%llx"
+ "Late unplug detected, bypassing display reset"
+ "M3 diags cmd type %u timed out after %u ms with no response, returning busy"
+ "Parser e: failed to set PTUC TLS RR LUT dbv_nits=%d, attempt %u/%u\n"
+ "Skip notifying hotplug to AP since it's already notified\n"
+ "Trigger mode set for display wake\n"
+ "[AFK]%s: service=0x%llx retrieving DPTX FIFO stats"
+ "[AFK]%s: service=0x%llx retrieving health stats"
+ "[AFK]Failed to set initial vsyncRate, 0x%08x is not a supported timing"
+ "[AFK]Set initial vsync rate 0x%08x"
+ "[AFK]setHeadless = %u, force = %u"
+ "dBIC header version=%u"
+ "display wall"
+ "dual pipe"
+ "handleDPTXFIFOCmd"
+ "handleHealthMonitorCmd"
+ "initial vsync rate set to 0x%x (16.16 Hz) from saved EAN mode info"
+ "initial vsync rate: setInitialVSyncRate( 0x%x ) failed with 0x%x"
+ "mode filtered, no valid TSQ point: frame %u us < PIODMA+ISR reserve %u us + %u%% content window"
+ "update_hdcp_encryption_status"
- "%s: connected sink advertises %u max DSC slices per line"
- "%s: no vi for DSC caps"
- "A441_callback__"
- "A442_callback__"
- "A444_callback__"
- "A450_callback__"
- "Disabling sync pipe mode. Other pipe failed link\n"
- "IOMFB: power reset in sleep_media\n"
- "Parser e: failed to set PTUC TLS RR LUT brightness %d\n"
- "[AFK]DCPExpertEPClient::handleCommand: service=0x%llx retrieving health stats"
- "[AFK]setHeadless = %u"
- "getPlatformExtDisplayLimits"
- "update_hdcp_encryption_status: startThread failed 0x%x"
```
