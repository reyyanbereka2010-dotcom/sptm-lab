## HearingUtilities

> `/System/Library/PrivateFrameworks/HearingUtilities.framework/HearingUtilities`

```diff

-539.1.1.0.0
-  __TEXT.__text: 0xba044
-  __TEXT.__objc_methlist: 0x9434
-  __TEXT.__const: 0x7e4
+543.2.3.0.0
+  __TEXT.__text: 0xbb80c
+  __TEXT.__objc_methlist: 0x9484
+  __TEXT.__const: 0x7f4
   __TEXT.__dlopen_cstrs: 0x85c
-  __TEXT.__cstring: 0x60da
+  __TEXT.__cstring: 0x6104
   __TEXT.__swift5_typeref: 0x2a5
   __TEXT.__swift5_capture: 0x1d8
   __TEXT.__constg_swiftt: 0x1a0

   __TEXT.__swift5_assocty: 0x30
   __TEXT.__swift5_proto: 0x14
   __TEXT.__swift5_types: 0x1c
-  __TEXT.__oslogstring: 0xfdda
-  __TEXT.__gcc_except_tab: 0x290c
-  __TEXT.__unwind_info: 0x2ce8
+  __TEXT.__oslogstring: 0x102b9
+  __TEXT.__gcc_except_tab: 0x297c
+  __TEXT.__unwind_info: 0x2d10
   __TEXT.__eh_frame: 0x70
   __TEXT.__objc_stubs: 0x0
   __TEXT.__auth_stubs: 0x0
   __TEXT.__objc_classname: 0x0
   __TEXT.__objc_methname: 0x0
   __TEXT.__objc_methtype: 0x0
-  __DATA_CONST.__const: 0x37e8
+  __DATA_CONST.__const: 0x3830
   __DATA_CONST.__objc_classlist: 0x218
   __DATA_CONST.__objc_catlist: 0x30
   __DATA_CONST.__objc_protolist: 0x120
   __DATA_CONST.__objc_imageinfo: 0x8
-  __DATA_CONST.__objc_selrefs: 0x56b8
+  __DATA_CONST.__objc_selrefs: 0x5708
   __DATA_CONST.__objc_protorefs: 0x18
   __DATA_CONST.__objc_superrefs: 0x1a0
   __DATA_CONST.__objc_arraydata: 0x3f0
-  __DATA_CONST.__got: 0x778
-  __AUTH_CONST.__const: 0x1638
+  __DATA_CONST.__got: 0x780
+  __AUTH_CONST.__const: 0x1658
   __AUTH_CONST.__cfstring: 0x5d80
-  __AUTH_CONST.__objc_const: 0xc0a8
+  __AUTH_CONST.__objc_const: 0xc0d8
   __AUTH_CONST.__objc_intobj: 0xa68
   __AUTH_CONST.__objc_dictobj: 0x410
   __AUTH_CONST.__objc_arrayobj: 0x1e0

   __AUTH_CONST.__auth_ptr: 0x120
   __AUTH.__objc_data: 0x11d8
   __AUTH.__data: 0xa8
-  __DATA.__objc_ivar: 0xa28
+  __DATA.__objc_ivar: 0xa2c
   __DATA.__data: 0xf80
-  __DATA.__bss: 0x820
+  __DATA.__bss: 0x828
   __DATA_DIRTY.__objc_data: 0x5a8
   __DATA_DIRTY.__data: 0xc8
   __DATA_DIRTY.__bss: 0xd0

   - /usr/lib/swift/libswift_Builtin_float.dylib
   - /usr/lib/swift/libswiftos.dylib
   - /usr/lib/swift/libswiftsimd.dylib
-  Functions: 4138
-  Symbols:   6451
+  Functions: 4149
+  Symbols:   6466
   CStrings:  0
 
Symbols:
+ -[HUComfortSoundsController allActiveCallsEnded]
+ -[HUNoiseController addArtifactsDetectedIntervalWithStartDate:endDate:]
+ -[HUNoiseController artifactsDetectedIntervals]
+ -[HUNoiseController exposureDatumsFromSamples:]
+ -[HUNoiseController pruneExpiredArtifactsDetectedIntervalsForEndDate:]
+ -[HUNoiseController removeNoiseSamplesWithArtifacts:]
+ -[HUNoiseController setArtifactsDetectedIntervals:]
+ GCC_except_table3136
+ GCC_except_table3166
+ GCC_except_table3187
+ GCC_except_table3188
+ GCC_except_table3196
+ GCC_except_table3205
+ GCC_except_table3217
+ GCC_except_table3219
+ GCC_except_table3275
+ GCC_except_table3302
+ GCC_except_table3380
+ GCC_except_table3384
+ GCC_except_table3385
+ GCC_except_table3409
+ GCC_except_table3415
+ GCC_except_table3421
+ GCC_except_table3424
+ GCC_except_table3436
+ GCC_except_table3444
+ GCC_except_table3451
+ GCC_except_table3465
+ GCC_except_table3467
+ GCC_except_table3477
+ GCC_except_table3480
+ GCC_except_table3489
+ GCC_except_table3492
+ GCC_except_table3494
+ GCC_except_table3519
+ GCC_except_table3582
+ GCC_except_table3588
+ GCC_except_table3592
+ GCC_except_table3663
+ GCC_except_table3665
+ GCC_except_table3708
+ GCC_except_table3745
+ GCC_except_table3820
+ GCC_except_table3838
+ GCC_except_table3841
+ GCC_except_table3851
+ _AVSystemController_RouteDescriptionKey_RouteUID
+ _OBJC_IVAR_$_HUNoiseController._artifactsDetectedIntervals
+ ___47-[HUNoiseController exposureDatumsFromSamples:]_block_invoke
+ ___48-[HUComfortSoundsController allActiveCallsEnded]_block_invoke
+ ___69-[HUComfortSoundsController calculateVolumeForSessionWithCompletion:]_block_invoke
+ ___block_descriptor_32_e41_q24?0"HUNoiseSample"8"HUNoiseSample"16l
+ ___block_descriptor_48_e8_32s40w_e20_v20?0B8"NSError"12ls32l8w40l8
+ ___block_descriptor_72_e8_32s40s48r56r64r_e39_v32?0"NSString"8"NSDictionary"16^B24ls32l8s40l8r48l8r56l8r64l8
- GCC_except_table3133
- GCC_except_table3163
- GCC_except_table3184
- GCC_except_table3185
- GCC_except_table3193
- GCC_except_table3202
- GCC_except_table3211
- GCC_except_table3216
- GCC_except_table3272
- GCC_except_table3299
- GCC_except_table3378
- GCC_except_table3379
- GCC_except_table3398
- GCC_except_table3404
- GCC_except_table3410
- GCC_except_table3413
- GCC_except_table3425
- GCC_except_table3433
- GCC_except_table3440
- GCC_except_table3445
- GCC_except_table3454
- GCC_except_table3466
- GCC_except_table3469
- GCC_except_table3478
- GCC_except_table3481
- GCC_except_table3483
- GCC_except_table3508
- GCC_except_table3571
- GCC_except_table3577
- GCC_except_table3581
- GCC_except_table3652
- GCC_except_table3654
- GCC_except_table3697
- GCC_except_table3734
- GCC_except_table3809
- GCC_except_table3827
- GCC_except_table3830
- GCC_except_table3840
- ___block_descriptor_56_e8_32s40s48r_e39_v32?0"NSString"8"NSDictionary"16^B24ls32l8s40l8r48l8
```
