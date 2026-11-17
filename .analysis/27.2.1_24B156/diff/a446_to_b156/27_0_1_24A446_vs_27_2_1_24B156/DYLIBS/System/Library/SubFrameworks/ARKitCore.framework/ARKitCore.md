## ARKitCore

> `/System/Library/SubFrameworks/ARKitCore.framework/ARKitCore`

### Sections with Same Size but Changed Content

- `__TEXT.__cstring`

```diff

-781.0.7.0.0
-  __TEXT.__text: 0x19ad54
+781.40.6.0.0
+  __TEXT.__text: 0x19aeac
   __TEXT.__objc_methlist: 0x1143c
-  __TEXT.__const: 0x25d78
+  __TEXT.__const: 0x25d88
   __TEXT.__cstring: 0x1d99a
-  __TEXT.__gcc_except_tab: 0x13490
-  __TEXT.__oslogstring: 0x20dc6
+  __TEXT.__gcc_except_tab: 0x13584
+  __TEXT.__oslogstring: 0x20dbe
   __TEXT.__ustring: 0xe6
-  __TEXT.__unwind_info: 0x6ad0
+  __TEXT.__unwind_info: 0x6af8
   __TEXT.__objc_stubs: 0x0
   __TEXT.__auth_stubs: 0x0
   __TEXT.__objc_classname: 0x0

   __DATA_CONST.__got: 0x15f8
   __AUTH_CONST.__const: 0x3e18
   __AUTH_CONST.__cfstring: 0xff40
-  __AUTH_CONST.__objc_const: 0x3d0e0
+  __AUTH_CONST.__objc_const: 0x3d120
   __AUTH_CONST.__weak_auth_got: 0x60
   __AUTH_CONST.__objc_doubleobj: 0x390
   __AUTH_CONST.__objc_arrayobj: 0x5d0

   __AUTH_CONST.__objc_intobj: 0x38b8
   __AUTH_CONST.__auth_got: 0x1f10
   __AUTH_CONST.__auth_ptr: 0x0
-  __AUTH.__objc_data: 0xf0
-  __AUTH.__data: 0x10
-  __DATA.__objc_ivar: 0x2038
-  __DATA.__data: 0x1c90
+  __DATA.__objc_ivar: 0x2040
+  __DATA.__data: 0x40
   __DATA.__crash_info: 0x148
-  __DATA.__bss: 0x19a8
+  __DATA.__bss: 0x1998
   __DATA.__common: 0x8
-  __DATA_DIRTY.__objc_data: 0x5500
-  __DATA_DIRTY.__data: 0x10
+  __DATA_DIRTY.__objc_data: 0x55f0
+  __DATA_DIRTY.__data: 0x1c70
   __DATA_DIRTY.__common: 0x28
   __DATA_DIRTY.__bss: 0xa90
   - /System/Library/Frameworks/AVFoundation.framework/AVFoundation

   - /usr/lib/libchannel.dylib
   - /usr/lib/libobjc.A.dylib
   - /usr/lib/librealtime_safety.dylib
-  Functions: 8024
-  Symbols:   14602
-  CStrings:  4554
+  Functions: 8025
+  Symbols:   14604
+  CStrings:  4553
 
Symbols:
+ _OBJC_IVAR_$_ARCubemapCompletion._espressoLock
+ _OBJC_IVAR_$_ARReplaySensorPublic._metadataCacheLock
Functions:
+ sub_2c3559720
~ -[ARReplaySensorPublic initWithSequenceURL:replayMode:] : 3472 -> 3484
~ -[ARReplaySensorPublic prepareForReplay] : 2744 -> 2832
~ -[ARReplaySensorPublic _endReplay] : 224 -> 136
~ -[ARReplaySensorPublic getWrappedItemsFromStream:upToMovieTime:withBlock:] : 476 -> 528
~ ___34+[ARKitUserDefaults defaultValues]_block_invoke : 2264 -> 2280
~ -[ARCubemapCompletion init] : 4156 -> 4160
~ -[ARCubemapCompletion completeLatLongImage:] : 308 -> 388
~ __ZN5arkit10loadParamsE22ARNoiseModelIdentifierRNSt3__16vectorIfNS1_9allocatorIfEEEERNS2_IS5_NS3_IS5_EEEERNS2_IS8_NS3_IS8_EEEESC_S6_ : 24948 -> 25012
~ +[ARNoiseParameters modelIdentifierForDevicePosition:longEdgeImageResolution:] : 2368 -> 2416
~ -[ARViewRotationAngleProvider _deliverPreviewAngle:] : 472 -> 480
CStrings:
+ "%{public}@ <%p>: Delivering viewRotationAngle %f degrees (preview angle %.0f)"
- "%{public}@ <%p>: Delivering view rotation angle %f degrees"
- "%{public}@ <%p>: endReplay"
```
