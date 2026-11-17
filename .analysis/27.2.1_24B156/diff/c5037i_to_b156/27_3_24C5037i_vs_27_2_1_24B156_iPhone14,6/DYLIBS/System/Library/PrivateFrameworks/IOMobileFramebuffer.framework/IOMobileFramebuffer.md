## IOMobileFramebuffer

> `/System/Library/PrivateFrameworks/IOMobileFramebuffer.framework/IOMobileFramebuffer`

```diff

-700.51.10.0.0
-  __TEXT.__text: 0x3b794
+700.50.112.5.0
+  __TEXT.__text: 0x3b768
   __TEXT.__gcc_except_tab: 0x240
   __TEXT.__const: 0x1b04
-  __TEXT.__cstring: 0x9693
-  __TEXT.__unwind_info: 0x948
+  __TEXT.__cstring: 0x9793
+  __TEXT.__unwind_info: 0x938
   __TEXT.__auth_stubs: 0x0
   __DATA_CONST.__const: 0xb8
   __DATA_CONST.__weak_got: 0x10

   - /usr/lib/libc++.1.dylib
   Functions: 929
   Symbols:   1101
-  CStrings:  951
+  CStrings:  955
 
Functions:
~ _IOMobileFramebufferOpenByName : 1564 -> 1560
~ _virt_SwapEnd : 640 -> 636
~ _IOMobileFramebufferGetWirelessSurfaceWithOptions : 400 -> 392
~ _virt_SwapCancel : 272 -> 268
~ _kern_SwapSetPostBlendLayer : 396 -> 372
~ _kern_SwapSetPostBlendLayerEventWait : 136 -> 112
~ _kern_SwapSetPostBlendLayerEventSignalOnGlass : 8 -> 64
~ _kern_SwapSetPostBlendLayerEventSignal : 136 -> 112
~ _virt_CreateStatistics : 216 -> 208
CStrings:
+ "%s - event=%p signalOnGlassValue=0x%llx\n"
+ "%s - postBlendLayer=%d event=%p signalValue=0x%llx\n"
+ "%s - postBlendLayer=%d event=%p waitValue=0x%llx\n"
+ "IOReturn kern_SwapSetPostBlendLayerEventSignalOnGlass(IOMobileFramebufferRef, IOSurfaceSharedEventRef, uint64_t)"
```
