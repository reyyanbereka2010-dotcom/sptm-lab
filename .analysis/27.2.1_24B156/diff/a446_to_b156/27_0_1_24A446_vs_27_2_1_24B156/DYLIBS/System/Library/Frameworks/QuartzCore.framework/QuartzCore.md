## QuartzCore

> `/System/Library/Frameworks/QuartzCore.framework/QuartzCore`

```diff

-1223.0.18.0.0
-  __TEXT.__text: 0x3faa60
-  __TEXT.__objc_methlist: 0xbbdc
-  __TEXT.__const: 0x19ba0
+1223.10.19.0.0
+  __TEXT.__text: 0x405468
+  __TEXT.__objc_methlist: 0xbc94
+  __TEXT.__const: 0x19c00
   __TEXT.__dlopen_cstrs: 0xe0
-  __TEXT.__cstring: 0x29aff
-  __TEXT.__gcc_except_tab: 0x9fa4
-  __TEXT.__oslogstring: 0x132a1
-  __TEXT.__unwind_info: 0x9498
+  __TEXT.__cstring: 0x29d4a
+  __TEXT.__gcc_except_tab: 0xa09c
+  __TEXT.__oslogstring: 0x13a5f
+  __TEXT.__unwind_info: 0x95c0
   __TEXT.__objc_stubs: 0x0
   __TEXT.__auth_stubs: 0x0
   __TEXT.__objc_classname: 0x0
   __TEXT.__objc_methname: 0x0
   __TEXT.__objc_methtype: 0x0
-  __DATA_CONST.__const: 0x10c50
+  __DATA_CONST.__const: 0x115c0
   __DATA_CONST.__objc_classlist: 0x468
   __DATA_CONST.__objc_catlist: 0x60
   __DATA_CONST.__objc_protolist: 0xd8
   __DATA_CONST.__objc_imageinfo: 0x8
-  __DATA_CONST.__objc_selrefs: 0x5d18
+  __DATA_CONST.__objc_selrefs: 0x5d88
   __DATA_CONST.__objc_protorefs: 0x18
   __DATA_CONST.__objc_superrefs: 0x4e8
   __DATA_CONST.__objc_arraydata: 0x3d00
   __DATA_CONST.__got: 0xdd0
-  __AUTH_CONST.__const: 0x185c0
-  __AUTH_CONST.__cfstring: 0x18b80
-  __AUTH_CONST.__objc_const: 0xee38
+  __AUTH_CONST.__const: 0x18c00
+  __AUTH_CONST.__cfstring: 0x18c00
+  __AUTH_CONST.__objc_const: 0xee88
   __AUTH_CONST.__weak_auth_got: 0x28
   __AUTH_CONST.__objc_floatobj: 0x20
   __AUTH_CONST.__objc_doubleobj: 0x150
   __AUTH_CONST.__objc_intobj: 0x49b0
   __AUTH_CONST.__objc_dictobj: 0x348
   __AUTH_CONST.__objc_arrayobj: 0x30
-  __AUTH_CONST.__auth_got: 0x2b78
+  __AUTH_CONST.__auth_got: 0x2ba0
   __AUTH_CONST.__auth_ptr: 0x0
-  __AUTH.__objc_data: 0x1450
+  __AUTH.__objc_data: 0x1388
   __AUTH.__data: 0x60
   __DATA.__objc_ivar: 0x754
   __DATA.__data: 0x1450
   __DATA.__crash_info: 0x148
-  __DATA.__bss: 0x4680
+  __DATA.__bss: 0x47a0
   __DATA.__common: 0x10
-  __DATA_DIRTY.__objc_data: 0x17c0
+  __DATA_DIRTY.__objc_data: 0x1888
   __DATA_DIRTY.__data: 0x620
-  __DATA_DIRTY.__bss: 0x69a0
+  __DATA_DIRTY.__bss: 0x6b70
   - /System/Library/Frameworks/Accelerate.framework/Accelerate
   - /System/Library/Frameworks/CoreFoundation.framework/CoreFoundation
   - /System/Library/Frameworks/CoreGraphics.framework/CoreGraphics

   - /usr/lib/libcompression.dylib
   - /usr/lib/libobjc.A.dylib
   - /usr/lib/libxml2.2.dylib
-  Functions: 12783
-  Symbols:   19904
-  CStrings:  8601
+  Functions: 12863
+  Symbols:   20010
+  CStrings:  8652
 
Symbols:
+ +[CATransaction(CATransactionPrivate) batchAsynchronously]
+ -[CAContext resizeAnchorContentLayerContextId]
+ -[CAContext resizeAnchorContentLayerRenderId]
+ -[CAContext setResizeAnchorContentLayerContextId:]
+ -[CAContext setResizeAnchorContentLayerRenderId:]
+ -[CADisplay _getSecureIndicatorSteadyDeadlineForType:kind:deadline:]
+ -[CAFrameRateRangeGroup initWithDisplayId:heartbeatRate:minimumFrameDuration:supportsVRR:compatQuantaMode:serverCompatQuantaMode:]
+ -[CASDFLayer experimentalCulling]
+ -[CASDFLayer setExperimentalCulling:]
+ -[CASecureIndicatorLayer remainingTimeAsSteadyForDisplay:]
+ -[CASecureIndicatorLayer remainingTimeToSteadyForDisplay:]
+ -[CAWindowServerDisplay apertureRect]
+ -[CAWindowServerDisplay frame]
+ -[CAWindowServerDisplay setApertureRect:]
+ -[_CADisplayLinkOverrideAssertion _recordOverriddenLink:]
+ -[_CADisplayLinkOverrideAssertion _restoreDisplayIfInvalidated]
+ GCC_except_table1003
+ GCC_except_table1004
+ GCC_except_table10067
+ GCC_except_table10069
+ GCC_except_table1007
+ GCC_except_table1008
+ GCC_except_table10088
+ GCC_except_table1009
+ GCC_except_table10090
+ GCC_except_table10234
+ GCC_except_table1024
+ GCC_except_table1026
+ GCC_except_table10273
+ GCC_except_table10429
+ GCC_except_table10600
+ GCC_except_table10647
+ GCC_except_table10686
+ GCC_except_table10852
+ GCC_except_table10855
+ GCC_except_table10856
+ GCC_except_table10860
+ GCC_except_table10924
+ GCC_except_table11176
+ GCC_except_table11177
+ GCC_except_table11178
+ GCC_except_table11180
+ GCC_except_table11199
+ GCC_except_table11459
+ GCC_except_table11493
+ GCC_except_table11498
+ GCC_except_table11647
+ GCC_except_table11649
+ GCC_except_table11652
+ GCC_except_table11673
+ GCC_except_table12064
+ GCC_except_table12118
+ GCC_except_table12353
+ GCC_except_table12375
+ GCC_except_table12377
+ GCC_except_table12402
+ GCC_except_table12414
+ GCC_except_table12415
+ GCC_except_table12452
+ GCC_except_table12482
+ GCC_except_table12484
+ GCC_except_table12486
+ GCC_except_table12488
+ GCC_except_table12494
+ GCC_except_table12500
+ GCC_except_table12504
+ GCC_except_table12507
+ GCC_except_table12565
+ GCC_except_table12617
+ GCC_except_table12618
+ GCC_except_table12654
+ GCC_except_table12659
+ GCC_except_table12672
+ GCC_except_table12837
+ GCC_except_table12843
+ GCC_except_table12847
+ GCC_except_table12854
+ GCC_except_table12856
+ GCC_except_table12900
+ GCC_except_table12948
+ GCC_except_table13039
+ GCC_except_table13040
+ GCC_except_table13044
+ GCC_except_table13048
+ GCC_except_table1404
+ GCC_except_table1444
+ GCC_except_table1449
+ GCC_except_table1458
+ GCC_except_table1486
+ GCC_except_table1487
+ GCC_except_table1494
+ GCC_except_table1496
+ GCC_except_table1497
+ GCC_except_table1630
+ GCC_except_table1636
+ GCC_except_table1748
+ GCC_except_table1800
+ GCC_except_table1809
+ GCC_except_table1815
+ GCC_except_table1817
+ GCC_except_table1831
+ GCC_except_table1834
+ GCC_except_table2080
+ GCC_except_table2274
+ GCC_except_table2312
+ GCC_except_table2313
+ GCC_except_table2377
+ GCC_except_table246
+ GCC_except_table2491
+ GCC_except_table2496
+ GCC_except_table2500
+ GCC_except_table2501
+ GCC_except_table2506
+ GCC_except_table2510
+ GCC_except_table2514
+ GCC_except_table2552
+ GCC_except_table2553
+ GCC_except_table2556
+ GCC_except_table2557
+ GCC_except_table2558
+ GCC_except_table2559
+ GCC_except_table2561
+ GCC_except_table2564
+ GCC_except_table2597
+ GCC_except_table2619
+ GCC_except_table2650
+ GCC_except_table2663
+ GCC_except_table2685
+ GCC_except_table2690
+ GCC_except_table2702
+ GCC_except_table2704
+ GCC_except_table2715
+ GCC_except_table272
+ GCC_except_table2746
+ GCC_except_table2751
+ GCC_except_table2763
+ GCC_except_table2765
+ GCC_except_table2775
+ GCC_except_table2781
+ GCC_except_table2800
+ GCC_except_table2805
+ GCC_except_table2817
+ GCC_except_table2819
+ GCC_except_table2830
+ GCC_except_table2854
+ GCC_except_table2866
+ GCC_except_table2869
+ GCC_except_table2928
+ GCC_except_table2982
+ GCC_except_table2991
+ GCC_except_table2994
+ GCC_except_table2998
+ GCC_except_table3019
+ GCC_except_table3022
+ GCC_except_table3037
+ GCC_except_table3040
+ GCC_except_table3049
+ GCC_except_table3053
+ GCC_except_table3056
+ GCC_except_table3063
+ GCC_except_table3066
+ GCC_except_table307
+ GCC_except_table3075
+ GCC_except_table3078
+ GCC_except_table3088
+ GCC_except_table3091
+ GCC_except_table310
+ GCC_except_table3118
+ GCC_except_table3121
+ GCC_except_table313
+ GCC_except_table3134
+ GCC_except_table3137
+ GCC_except_table3141
+ GCC_except_table3164
+ GCC_except_table319
+ GCC_except_table322
+ GCC_except_table325
+ GCC_except_table328
+ GCC_except_table3615
+ GCC_except_table3620
+ GCC_except_table3679
+ GCC_except_table3687
+ GCC_except_table3702
+ GCC_except_table390
+ GCC_except_table3983
+ GCC_except_table4121
+ GCC_except_table4145
+ GCC_except_table4146
+ GCC_except_table4288
+ GCC_except_table4289
+ GCC_except_table4291
+ GCC_except_table4372
+ GCC_except_table4385
+ GCC_except_table4387
+ GCC_except_table4391
+ GCC_except_table4392
+ GCC_except_table4395
+ GCC_except_table4396
+ GCC_except_table4400
+ GCC_except_table4405
+ GCC_except_table4530
+ GCC_except_table4793
+ GCC_except_table4933
+ GCC_except_table4935
+ GCC_except_table4944
+ GCC_except_table4950
+ GCC_except_table4952
+ GCC_except_table4973
+ GCC_except_table4983
+ GCC_except_table4993
+ GCC_except_table4999
+ GCC_except_table500
+ GCC_except_table5001
+ GCC_except_table5002
+ GCC_except_table5004
+ GCC_except_table5007
+ GCC_except_table5008
+ GCC_except_table5009
+ GCC_except_table501
+ GCC_except_table5010
+ GCC_except_table5012
+ GCC_except_table5020
+ GCC_except_table5021
+ GCC_except_table5025
+ GCC_except_table5027
+ GCC_except_table504
+ GCC_except_table515
+ GCC_except_table5187
+ GCC_except_table519
+ GCC_except_table5190
+ GCC_except_table5208
+ GCC_except_table5210
+ GCC_except_table5217
+ GCC_except_table5218
+ GCC_except_table523
+ GCC_except_table527
+ GCC_except_table529
+ GCC_except_table531
+ GCC_except_table534
+ GCC_except_table540
+ GCC_except_table552
+ GCC_except_table558
+ GCC_except_table5611
+ GCC_except_table5613
+ GCC_except_table5614
+ GCC_except_table5616
+ GCC_except_table5626
+ GCC_except_table564
+ GCC_except_table5641
+ GCC_except_table5643
+ GCC_except_table5645
+ GCC_except_table5648
+ GCC_except_table565
+ GCC_except_table5662
+ GCC_except_table5667
+ GCC_except_table5693
+ GCC_except_table5702
+ GCC_except_table5716
+ GCC_except_table5718
+ GCC_except_table5722
+ GCC_except_table5738
+ GCC_except_table5739
+ GCC_except_table5740
+ GCC_except_table5745
+ GCC_except_table5747
+ GCC_except_table5749
+ GCC_except_table5751
+ GCC_except_table5752
+ GCC_except_table577
+ GCC_except_table5816
+ GCC_except_table5818
+ GCC_except_table5877
+ GCC_except_table5878
+ GCC_except_table5881
+ GCC_except_table5882
+ GCC_except_table5884
+ GCC_except_table5891
+ GCC_except_table6130
+ GCC_except_table618
+ GCC_except_table6196
+ GCC_except_table6206
+ GCC_except_table621
+ GCC_except_table6210
+ GCC_except_table6211
+ GCC_except_table6216
+ GCC_except_table6219
+ GCC_except_table6224
+ GCC_except_table623
+ GCC_except_table6235
+ GCC_except_table625
+ GCC_except_table6251
+ GCC_except_table6255
+ GCC_except_table626
+ GCC_except_table6275
+ GCC_except_table6329
+ GCC_except_table6353
+ GCC_except_table6354
+ GCC_except_table6368
+ GCC_except_table6371
+ GCC_except_table6390
+ GCC_except_table6396
+ GCC_except_table6416
+ GCC_except_table6422
+ GCC_except_table6430
+ GCC_except_table6476
+ GCC_except_table6482
+ GCC_except_table6485
+ GCC_except_table6525
+ GCC_except_table6534
+ GCC_except_table6546
+ GCC_except_table661
+ GCC_except_table679
+ GCC_except_table682
+ GCC_except_table6863
+ GCC_except_table6866
+ GCC_except_table6868
+ GCC_except_table6895
+ GCC_except_table6897
+ GCC_except_table6901
+ GCC_except_table6902
+ GCC_except_table6906
+ GCC_except_table6908
+ GCC_except_table6927
+ GCC_except_table6934
+ GCC_except_table6935
+ GCC_except_table6942
+ GCC_except_table7006
+ GCC_except_table7007
+ GCC_except_table7011
+ GCC_except_table7157
+ GCC_except_table733
+ GCC_except_table738
+ GCC_except_table739
+ GCC_except_table751
+ GCC_except_table760
+ GCC_except_table7616
+ GCC_except_table7623
+ GCC_except_table7628
+ GCC_except_table7629
+ GCC_except_table7630
+ GCC_except_table7633
+ GCC_except_table7642
+ GCC_except_table7647
+ GCC_except_table765
+ GCC_except_table7654
+ GCC_except_table7656
+ GCC_except_table7657
+ GCC_except_table7662
+ GCC_except_table7683
+ GCC_except_table7690
+ GCC_except_table7691
+ GCC_except_table7693
+ GCC_except_table7695
+ GCC_except_table7700
+ GCC_except_table7704
+ GCC_except_table7705
+ GCC_except_table7706
+ GCC_except_table7708
+ GCC_except_table7716
+ GCC_except_table7720
+ GCC_except_table7722
+ GCC_except_table7724
+ GCC_except_table773
+ GCC_except_table7744
+ GCC_except_table7745
+ GCC_except_table776
+ GCC_except_table780
+ GCC_except_table781
+ GCC_except_table7928
+ GCC_except_table7930
+ GCC_except_table813
+ GCC_except_table8151
+ GCC_except_table8156
+ GCC_except_table8157
+ GCC_except_table816
+ GCC_except_table8162
+ GCC_except_table8176
+ GCC_except_table8177
+ GCC_except_table818
+ GCC_except_table824
+ GCC_except_table829
+ GCC_except_table8295
+ GCC_except_table8299
+ GCC_except_table8303
+ GCC_except_table831
+ GCC_except_table8341
+ GCC_except_table8344
+ GCC_except_table8345
+ GCC_except_table8350
+ GCC_except_table8351
+ GCC_except_table8355
+ GCC_except_table8358
+ GCC_except_table8367
+ GCC_except_table8369
+ GCC_except_table8370
+ GCC_except_table8371
+ GCC_except_table8372
+ GCC_except_table8378
+ GCC_except_table8405
+ GCC_except_table8409
+ GCC_except_table8410
+ GCC_except_table8411
+ GCC_except_table842
+ GCC_except_table843
+ GCC_except_table851
+ GCC_except_table8530
+ GCC_except_table8532
+ GCC_except_table8533
+ GCC_except_table8535
+ GCC_except_table8536
+ GCC_except_table8541
+ GCC_except_table8554
+ GCC_except_table8555
+ GCC_except_table8571
+ GCC_except_table8573
+ GCC_except_table8579
+ GCC_except_table8581
+ GCC_except_table8583
+ GCC_except_table8584
+ GCC_except_table8585
+ GCC_except_table8588
+ GCC_except_table8595
+ GCC_except_table8596
+ GCC_except_table8597
+ GCC_except_table860
+ GCC_except_table8600
+ GCC_except_table8603
+ GCC_except_table8605
+ GCC_except_table8609
+ GCC_except_table8610
+ GCC_except_table8613
+ GCC_except_table8614
+ GCC_except_table8615
+ GCC_except_table8616
+ GCC_except_table8618
+ GCC_except_table8621
+ GCC_except_table8625
+ GCC_except_table8627
+ GCC_except_table864
+ GCC_except_table8648
+ GCC_except_table8651
+ GCC_except_table8659
+ GCC_except_table8661
+ GCC_except_table8665
+ GCC_except_table8677
+ GCC_except_table8685
+ GCC_except_table8686
+ GCC_except_table8688
+ GCC_except_table8691
+ GCC_except_table8692
+ GCC_except_table8694
+ GCC_except_table8702
+ GCC_except_table8704
+ GCC_except_table8706
+ GCC_except_table8710
+ GCC_except_table8712
+ GCC_except_table8713
+ GCC_except_table8714
+ GCC_except_table8715
+ GCC_except_table8717
+ GCC_except_table873
+ GCC_except_table8732
+ GCC_except_table878
+ GCC_except_table8812
+ GCC_except_table8814
+ GCC_except_table8821
+ GCC_except_table8822
+ GCC_except_table8823
+ GCC_except_table8824
+ GCC_except_table8825
+ GCC_except_table8826
+ GCC_except_table8827
+ GCC_except_table8833
+ GCC_except_table8837
+ GCC_except_table8838
+ GCC_except_table8841
+ GCC_except_table8846
+ GCC_except_table8848
+ GCC_except_table8849
+ GCC_except_table8858
+ GCC_except_table8860
+ GCC_except_table8862
+ GCC_except_table8951
+ GCC_except_table8952
+ GCC_except_table8953
+ GCC_except_table8954
+ GCC_except_table8957
+ GCC_except_table8958
+ GCC_except_table8962
+ GCC_except_table8963
+ GCC_except_table8968
+ GCC_except_table8969
+ GCC_except_table8971
+ GCC_except_table8976
+ GCC_except_table8980
+ GCC_except_table8982
+ GCC_except_table9027
+ GCC_except_table9032
+ GCC_except_table9034
+ GCC_except_table9035
+ GCC_except_table920
+ GCC_except_table924
+ GCC_except_table927
+ GCC_except_table930
+ GCC_except_table9362
+ GCC_except_table9371
+ GCC_except_table9374
+ GCC_except_table9375
+ GCC_except_table9376
+ GCC_except_table9377
+ GCC_except_table9378
+ GCC_except_table9382
+ GCC_except_table9383
+ GCC_except_table9386
+ GCC_except_table947
+ GCC_except_table948
+ GCC_except_table9515
+ GCC_except_table9522
+ GCC_except_table9523
+ GCC_except_table9544
+ GCC_except_table9555
+ GCC_except_table9623
+ GCC_except_table9624
+ GCC_except_table9629
+ GCC_except_table9631
+ GCC_except_table9632
+ GCC_except_table9659
+ GCC_except_table9700
+ GCC_except_table9704
+ GCC_except_table9730
+ GCC_except_table9731
+ GCC_except_table9733
+ GCC_except_table9735
+ GCC_except_table9737
+ GCC_except_table9738
+ GCC_except_table9742
+ GCC_except_table9743
+ GCC_except_table9744
+ GCC_except_table9748
+ GCC_except_table9750
+ GCC_except_table9751
+ GCC_except_table9752
+ GCC_except_table9754
+ GCC_except_table9758
+ GCC_except_table9770
+ GCC_except_table9772
+ GCC_except_table9782
+ GCC_except_table9784
+ GCC_except_table9785
+ GCC_except_table9787
+ GCC_except_table9788
+ GCC_except_table9789
+ GCC_except_table979
+ GCC_except_table9806
+ GCC_except_table981
+ GCC_except_table982
+ GCC_except_table9851
+ GCC_except_table9873
+ GCC_except_table9874
+ GCC_except_table9876
+ GCC_except_table9878
+ GCC_except_table988
+ GCC_except_table9956
+ GCC_except_table998
+ GCC_except_table999
+ _CADisplayGetServerCompatQuantaMode
+ _CADisplayGetServerFrameInterval
+ _CARenderDeserializerClearLastError
+ _CARenderDeserializerGetLastError
+ _CGColorSpaceCreateExtendedLinearized
+ _SILManagerIndicatorRemainingTimeAsSteadyForDisplay
+ _SILManagerIndicatorRemainingTimeToSteadyForDisplay
+ __XGetDisplayInfoShmem
+ __XGetSecureIndicatorSteadyDeadline
+ __XRegisterCommitBatch
+ __Z5x_newIN2CA6Render5Fence9BatchInfoEEPT_v
+ __Z5x_newIN2CA7Context14DeferredCommitEEPT_v
+ __ZL48CASecureIndicatorLayerSteadyDeadlineForIndicatorP8NSStringP9CADisplay35CASecureIndicatorSteadyDeadlineKind
+ __ZN11flatbuffers17FlatBufferBuilder10AddElementItEEvtT_S2_
+ __ZN2CA11Transaction18foreach_deleted_idEPFvmjPvEjS1_
+ __ZN2CA11Transaction5FenceD2Ev
+ __ZN2CA11Transaction5Level11free_levelsEPS1_
+ __ZN2CA12WindowServer11IOMFBServer27forward_frame_info_callbackEjPK14__CFDictionaryRKNS0_12IOMFBDisplay9FrameInfoEyyb
+ __ZN2CA12WindowServer12IOMFBDisplay16fbi_sil_callbackEdPv
+ __ZN2CA12WindowServer12IOMFBDisplay18update_framebufferEj
+ __ZN2CA12WindowServer12IOMFBDisplay21update_sil_power_holdEv
+ __ZN2CA12WindowServer12IOMFBDisplay23sil_power_hold_callbackEdPv
+ __ZN2CA12WindowServer12IOMFBDisplay28disable_indicator_brightnessEv
+ __ZN2CA12WindowServer12IOMFBDisplay31recompute_server_frame_intervalEv
+ __ZN2CA12WindowServer12IOMFBDisplay38recompute_server_frame_interval_lockedEPKc
+ __ZN2CA12WindowServer6SILMgr15end_swap_regionEPbdbbPNSt3__15arrayINS0_29SILCommittedIndicatorGeometryELm4EEE
+ __ZN2CA12WindowServer6SILMgr20turn_off_all_regionsEbPNSt3__15arrayINS1_11RegionStateELm4EEEPbb
+ __ZN2CA12WindowServer6SILMgr9set_powerEbbb
+ __ZN2CA12WindowServer6Server22get_display_info_shmemEPNS_6Render6ObjectEPvS5_
+ __ZN2CA12WindowServer6Server23set_frame_info_callbackEU13block_pointerFvjjyyyyjbbbfffyjbyyfbE
+ __ZN2CA12WindowServer6Server36get_secure_indicator_steady_deadlineEPNS_6Render6ObjectEPvS5_
+ __ZN2CA12WindowServer7Display20end_publish_deferralEv
+ __ZN2CA12WindowServer7Display21update_sil_power_holdEv
+ __ZN2CA12WindowServer7Display22begin_publish_deferralEv
+ __ZN2CA12WindowServer7Display23build_display_info_dataERNS0_15DisplayInfoDataE
+ __ZN2CA12WindowServer7Display23set_current_mode_forcedEv
+ __ZN2CA12WindowServer7Display26publish_display_info_stateEv
+ __ZN2CA19FrameRateArbitrator9arbitrateERNSt3__16vectorI20CAFrameIntervalRangeNS1_9allocatorIS3_EEEEjPKcS9_
+ __ZN2CA2FB11DecoderImpl16intern_atom_nameEPKc
+ __ZN2CA3OGL12MetalContext32create_variable_blur_mip_surfaceEPNS0_7SurfaceENS_6BoundsENS_4RectEjjfbNS0_15VarBlurEdgeModeEbbbb
+ __ZN2CA3OGL3$_48__invokeERNS_4RectEPv
+ __ZN2CA3OGL32compute_variable_blur_parametersEjjRKNS_6BoundsEfffbb
+ __ZN2CA3OGL7Context32create_variable_blur_mip_surfaceEPNS0_7SurfaceENS_6BoundsENS_4RectEjjfbNS0_15VarBlurEdgeModeEbbbb
+ __ZN2CA3OGLL17merge_end_alignedEffffffRKNS_4Vec2IfEES4_S4_S4_jjf
+ __ZN2CA6Render10ImageQueue22discard_snapshot_cacheEv
+ __ZN2CA6Render12_GLOBAL__N_122ResizeAnchorDependence3runEPNS0_6UpdateEdPNS0_6HandleEb
+ __ZN2CA6Render12_GLOBAL__N_122ResizeAnchorDependenceD0Ev
+ __ZN2CA6Render12_GLOBAL__N_122ResizeAnchorDependenceD1Ev
+ __ZN2CA6Render12_GLOBAL__N_134tear_down_resize_anchor_dependenceEPNS0_6Handle10DependenceE
+ __ZN2CA6Render13BackdropGroup10invalidateEPKNS_5ShapeE
+ __ZN2CA6Render21encode_add_input_timeEPNS0_7EncoderEd
+ __ZN2CA6Render33encode_add_remote_input_mach_timeEPNS0_7EncoderEy
+ __ZN2CA6Render41encode_set_resize_anchor_content_layer_idEPNS0_7EncoderEjm
+ __ZN2CA6Render5Fence18_gated_batch_countE
+ __ZN2CA6Render6Server15remove_callbackEPFvdPvES2_
+ __ZN2CA6Render6Update18fullfill_backdropsEPKNS_5ShapeES4_
+ __ZN2CA6Render7Context27schedule_dependence_removalEPNS0_6Handle10DependenceE
+ __ZN2CA6Render7Context31set_resize_anchor_content_layerEjm
+ __ZN2CA6Render7Context35resolve_resize_anchor_content_layerEPS1_mRN1X3RefINS0_6HandleEEE
+ __ZN2CA6Render7UpdaterL20place_hosted_contentERNS1_11GlobalStateERKNS1_11LocalState0EPNS0_9LayerNodeEPKNS0_9LayerHostEPKNS0_5LayerERKNS_4RectEbRNS_4Vec2IdEEPKNS_4Mat4IdEERSE_
+ __ZN2CA6Render7UpdaterL21content_frame_in_nodeEPNS0_9LayerNodeES3_
+ __ZN2CA6Render7UpdaterL39rebake_container_child_frame_transformsEPNS0_9LayerNodeEbPKNS_4Mat4IdEE
+ __ZN2CA7Context12is_deferringEv
+ __ZN2CA7Context39send_resize_anchor_content_layer_lockedEv
+ __ZN2CA7Display11DisplayLink12should_deferEyyb
+ __ZN2CA7Display22DisplayInfoStateHolder22new_display_info_stateEjPb
+ __ZN2CA7Display22DisplayInfoStateHolder4readERNS_12WindowServer15DisplayInfoDataE
+ __ZN2CA7Display7Display32timing_server_compat_quanta_modeEv
+ __ZNK2CA12WindowServer12IOMFBDisplay22last_submitted_swap_idEv
+ __ZNK2CA12WindowServer12IOMFBDisplay24sil_needs_blanked_renderEv
+ __ZNK2CA12WindowServer12IOMFBDisplay32secure_indicator_steady_deadlineEj35CASecureIndicatorSteadyDeadlineKindPy
+ __ZNK2CA12WindowServer12IOMFBDisplay7latencyEv
+ __ZNK2CA12WindowServer7Display22last_submitted_swap_idEv
+ __ZNK2CA12WindowServer7Display24sil_needs_blanked_renderEv
+ __ZNK2CA12WindowServer7Display32secure_indicator_steady_deadlineEj35CASecureIndicatorSteadyDeadlineKindPy
+ __ZNK2CA12WindowServer7Display7latencyEv
+ __ZNK2CA6Render10ImageQueue12is_protectedEPKNS0_6UpdateE
+ __ZNK2CA6Render10ImageQueue13current_imageEPKNS0_6UpdateE
+ __ZNK2CA6Render9LayerHost19lock_hosted_contextEv
+ __ZNK2CA6Render9LayerHost19observe_hosted_infoEv
+ __ZNK2CA6Render9LayerHost22observe_hosted_contextEv
+ __ZNSt3__111__introsortINS_17_ClassicAlgPolicyERZN2CA3OGL9LayerNode33cull_contained_sdf_element_layersEPNS3_5LayerEPKNS2_6Render8SDFLayerEE3$_0PZNS4_33cull_contained_sdf_element_layersES6_SA_E12ElementFrameLb0EEEvT1_SF_T0_NS_15iterator_traitsISF_E15difference_typeEb
+ __ZNSt3__111__sort_implB9fqn220106INS_17_ClassicAlgPolicyENS_11__wrap_iterIP22CAFrameIntervalRequestEEPFbRKS3_S7_EEEvT0_SA_RT1_
+ __ZNSt3__112__hash_tableINS_17__hash_value_typeIN2CA2FB10ResourceIDEN1X3RefINS2_6Render6ObjectEEEEENS_22__unordered_map_hasherIS4_NS_4pairIKS4_S9_EENS3_14ResourceIDHashENS_8equal_toIS4_EEEENS_21__unordered_map_equalIS4_SE_SH_SF_EENS_9allocatorISE_EEE22__deallocate_node_listB9fqn220106EPNS_16__hash_node_baseIPNS_11__hash_nodeISA_PvEEEE
+ __ZNSt3__127__insertion_sort_incompleteB9fqn220106INS_17_ClassicAlgPolicyERZN2CA3OGL9LayerNode33cull_contained_sdf_element_layersEPNS3_5LayerEPKNS2_6Render8SDFLayerEE3$_0PZNS4_33cull_contained_sdf_element_layersES6_SA_E12ElementFrameEEbT1_SF_T0_
+ __ZNSt3__16__treeIN11flatbuffers6OffsetINS1_6StringEEENS1_17FlatBufferBuilder19StringOffsetCompareENS_9allocatorIS4_EEE12__find_equalB9fqn220106IS4_EENS_4pairIPNS_15__tree_end_nodeIPNS_16__tree_node_baseIPvEEEERSG_EERKT_
+ __ZNSt3__16vectorI22CAFrameIntervalRequestNS_9allocatorIS1_EEE6insertENS_11__wrap_iterIPKS1_EERS6_
+ __ZNSt3__16vectorIPN2CA6Render6HandleENS_9allocatorIS4_EEE9push_backB9fqn220106EOS4_
+ __ZNSt3__17__sort3B9fqn220106INS_17_ClassicAlgPolicyERZN2CA6Render13BackdropGroup15finalize_updateEjbPvE3$_0PNS4_4ItemELi0EEEbT1_SA_SA_T0_
+ __ZNSt3__17__sort5B9fqn220106INS_17_ClassicAlgPolicyERZN2CA3OGL9LayerNode33cull_contained_sdf_element_layersEPNS3_5LayerEPKNS2_6Render8SDFLayerEE3$_0PZNS4_33cull_contained_sdf_element_layersES6_SA_E12ElementFrameLi0EEEvT1_SF_SF_SF_SF_T0_
+ __ZTVN2CA6Render12_GLOBAL__N_122ResizeAnchorDependenceE
+ __ZZ27CADeviceUseDisplayInfoShmemE1b
+ __ZZ27CADeviceUseDisplayInfoShmemE4once
+ __ZZ28CADeviceNeedsFBISILOnPowerOnE1b
+ __ZZ28CADeviceNeedsFBISILOnPowerOnE4once
+ __ZZL48CASecureIndicatorLayerSteadyDeadlineForIndicatorP8NSStringP9CADisplay35CASecureIndicatorSteadyDeadlineKindE7_before
+ __ZZN2CA2FB11DecoderImpl16intern_atom_nameEPKcE7_before
+ __ZZN2CA3OGL13RenderSurface8set_destEfjE7_before
+ __ZZN2CA3OGL9LayerNode33cull_contained_sdf_element_layersEPNS0_5LayerEPKNS_6Render8SDFLayerEENK3$_1clIS8_EEvS3_RT_
+ __ZZN2CA6Render6Update26apply_pending_50hz_cadenceEvE7pattern
+ __ZZNK2CA12WindowServer12IOMFBDisplay32secure_indicator_steady_deadlineEj35CASecureIndicatorSteadyDeadlineKindPyE7_before
+ __ZZNK2CA12WindowServer6SILMgr15steady_deadlineEjjPyE7_before
+ __ZZNK2CA7Display7Display32secure_indicator_steady_deadlineEj35CASecureIndicatorSteadyDeadlineKindPyE7_before
+ __ZZNK2CA7Display7Display32secure_indicator_steady_deadlineEj35CASecureIndicatorSteadyDeadlineKindPyE7_before_0
+ __ZZZ20get_setters_for_typeIN2CA6Render8SDFLayerEERKDavEUb_ENUlP10CASDFLayerPKS2_PKNS1_5LayerERKNSt3__112basic_stringIcNSD_11char_traitsIcEENSD_9allocatorIcEEEER25ReverseSerializationStateE4_8__invokeES7_S9_SC_SL_SN_
+ ___CADeviceNeedsFBISILOnPowerOn_block_invoke
+ ___CADeviceUseDisplayInfoShmem_block_invoke
+ ____ZN2CA12WindowServer6SILMgr34set_first_swap_opacity_forced_zeroEb_block_invoke
+ ___block_descriptor_40_e8_32o_e33_v16?0r^{?=IIQQQQIBBBfffQIBQQfB}8ls32l8
+ ___block_descriptor_40_e8_32o_e69_v116?0I8I12Q16Q24Q32Q40I48B52B56B60f64f68f72Q76I84B88Q92Q100f108B112ls32l8
+ _kCAFilterInputZeroFillEdges
+ _kCASnapshotAlternateLayout
+ _os_sync_wait_on_address
+ _os_sync_wake_by_address_all
- -[CAFrameRateRangeGroup initWithHeartbeatRate:minimumFrameDuration:supportsVRR:compatQuantaMode:serverCompatQuantaMode:]
- GCC_except_table10007
- GCC_except_table10009
- GCC_except_table10028
- GCC_except_table10030
- GCC_except_table1013
- GCC_except_table1015
- GCC_except_table10174
- GCC_except_table10213
- GCC_except_table10369
- GCC_except_table10538
- GCC_except_table10585
- GCC_except_table10624
- GCC_except_table10790
- GCC_except_table10793
- GCC_except_table10794
- GCC_except_table10798
- GCC_except_table10862
- GCC_except_table11114
- GCC_except_table11115
- GCC_except_table11116
- GCC_except_table11118
- GCC_except_table11135
- GCC_except_table11394
- GCC_except_table11428
- GCC_except_table11433
- GCC_except_table11582
- GCC_except_table11584
- GCC_except_table11587
- GCC_except_table11608
- GCC_except_table11998
- GCC_except_table12048
- GCC_except_table12281
- GCC_except_table12303
- GCC_except_table12305
- GCC_except_table12330
- GCC_except_table12342
- GCC_except_table12343
- GCC_except_table12380
- GCC_except_table12410
- GCC_except_table12412
- GCC_except_table12418
- GCC_except_table12424
- GCC_except_table12428
- GCC_except_table12431
- GCC_except_table12489
- GCC_except_table12541
- GCC_except_table12542
- GCC_except_table12578
- GCC_except_table12583
- GCC_except_table12596
- GCC_except_table12761
- GCC_except_table12767
- GCC_except_table12771
- GCC_except_table12778
- GCC_except_table12780
- GCC_except_table12824
- GCC_except_table12870
- GCC_except_table12960
- GCC_except_table12961
- GCC_except_table12965
- GCC_except_table12969
- GCC_except_table1386
- GCC_except_table1426
- GCC_except_table1431
- GCC_except_table1440
- GCC_except_table1461
- GCC_except_table1468
- GCC_except_table1469
- GCC_except_table1476
- GCC_except_table1478
- GCC_except_table1612
- GCC_except_table1618
- GCC_except_table1728
- GCC_except_table1780
- GCC_except_table1789
- GCC_except_table1795
- GCC_except_table1797
- GCC_except_table1811
- GCC_except_table1814
- GCC_except_table2060
- GCC_except_table2254
- GCC_except_table2292
- GCC_except_table2293
- GCC_except_table2357
- GCC_except_table242
- GCC_except_table2471
- GCC_except_table2474
- GCC_except_table2476
- GCC_except_table2481
- GCC_except_table2486
- GCC_except_table2490
- GCC_except_table2532
- GCC_except_table2533
- GCC_except_table2536
- GCC_except_table2537
- GCC_except_table2538
- GCC_except_table2539
- GCC_except_table2541
- GCC_except_table2544
- GCC_except_table2577
- GCC_except_table2599
- GCC_except_table2610
- GCC_except_table2625
- GCC_except_table2643
- GCC_except_table2670
- GCC_except_table268
- GCC_except_table2682
- GCC_except_table2684
- GCC_except_table2695
- GCC_except_table2706
- GCC_except_table2731
- GCC_except_table2743
- GCC_except_table2745
- GCC_except_table2755
- GCC_except_table2761
- GCC_except_table2780
- GCC_except_table2785
- GCC_except_table2797
- GCC_except_table2799
- GCC_except_table2810
- GCC_except_table2829
- GCC_except_table2834
- GCC_except_table2846
- GCC_except_table2908
- GCC_except_table2962
- GCC_except_table2971
- GCC_except_table2974
- GCC_except_table2978
- GCC_except_table2999
- GCC_except_table3002
- GCC_except_table3017
- GCC_except_table3020
- GCC_except_table3029
- GCC_except_table303
- GCC_except_table3033
- GCC_except_table3036
- GCC_except_table3043
- GCC_except_table3046
- GCC_except_table3054
- GCC_except_table3057
- GCC_except_table306
- GCC_except_table3067
- GCC_except_table3070
- GCC_except_table309
- GCC_except_table3097
- GCC_except_table3100
- GCC_except_table3113
- GCC_except_table3116
- GCC_except_table3120
- GCC_except_table3143
- GCC_except_table315
- GCC_except_table318
- GCC_except_table321
- GCC_except_table324
- GCC_except_table3594
- GCC_except_table3599
- GCC_except_table3658
- GCC_except_table3663
- GCC_except_table3678
- GCC_except_table386
- GCC_except_table3952
- GCC_except_table4087
- GCC_except_table4111
- GCC_except_table4112
- GCC_except_table4251
- GCC_except_table4252
- GCC_except_table4254
- GCC_except_table4335
- GCC_except_table4348
- GCC_except_table4350
- GCC_except_table4354
- GCC_except_table4355
- GCC_except_table4358
- GCC_except_table4359
- GCC_except_table4363
- GCC_except_table4368
- GCC_except_table4492
- GCC_except_table4752
- GCC_except_table4892
- GCC_except_table4894
- GCC_except_table4901
- GCC_except_table4902
- GCC_except_table4903
- GCC_except_table4909
- GCC_except_table4911
- GCC_except_table4921
- GCC_except_table4931
- GCC_except_table4936
- GCC_except_table4941
- GCC_except_table4951
- GCC_except_table4957
- GCC_except_table4959
- GCC_except_table496
- GCC_except_table4960
- GCC_except_table4965
- GCC_except_table4966
- GCC_except_table4967
- GCC_except_table4968
- GCC_except_table497
- GCC_except_table4970
- GCC_except_table4978
- GCC_except_table507
- GCC_except_table509
- GCC_except_table511
- GCC_except_table5144
- GCC_except_table5147
- GCC_except_table516
- GCC_except_table5165
- GCC_except_table5167
- GCC_except_table5174
- GCC_except_table5175
- GCC_except_table520
- GCC_except_table525
- GCC_except_table526
- GCC_except_table532
- GCC_except_table533
- GCC_except_table549
- GCC_except_table550
- GCC_except_table556
- GCC_except_table5567
- GCC_except_table5569
- GCC_except_table5570
- GCC_except_table5571
- GCC_except_table5582
- GCC_except_table5597
- GCC_except_table5600
- GCC_except_table5602
- GCC_except_table5605
- GCC_except_table5618
- GCC_except_table5619
- GCC_except_table5623
- GCC_except_table5628
- GCC_except_table5649
- GCC_except_table5651
- GCC_except_table5658
- GCC_except_table5659
- GCC_except_table5674
- GCC_except_table5678
- GCC_except_table5694
- GCC_except_table5696
- GCC_except_table5701
- GCC_except_table5705
- GCC_except_table5708
- GCC_except_table5772
- GCC_except_table5774
- GCC_except_table5831
- GCC_except_table5832
- GCC_except_table5835
- GCC_except_table5836
- GCC_except_table5838
- GCC_except_table5845
- GCC_except_table603
- GCC_except_table607
- GCC_except_table608
- GCC_except_table6083
- GCC_except_table609
- GCC_except_table614
- GCC_except_table6149
- GCC_except_table6159
- GCC_except_table6163
- GCC_except_table6164
- GCC_except_table6169
- GCC_except_table6172
- GCC_except_table6177
- GCC_except_table6188
- GCC_except_table6204
- GCC_except_table6208
- GCC_except_table6228
- GCC_except_table6282
- GCC_except_table6306
- GCC_except_table6307
- GCC_except_table6321
- GCC_except_table6324
- GCC_except_table6343
- GCC_except_table6349
- GCC_except_table6369
- GCC_except_table6375
- GCC_except_table6382
- GCC_except_table6383
- GCC_except_table6435
- GCC_except_table6438
- GCC_except_table6478
- GCC_except_table6487
- GCC_except_table6499
- GCC_except_table652
- GCC_except_table670
- GCC_except_table673
- GCC_except_table6812
- GCC_except_table6815
- GCC_except_table6817
- GCC_except_table6844
- GCC_except_table6846
- GCC_except_table6850
- GCC_except_table6851
- GCC_except_table6855
- GCC_except_table6857
- GCC_except_table6876
- GCC_except_table6883
- GCC_except_table6884
- GCC_except_table6891
- GCC_except_table6955
- GCC_except_table6956
- GCC_except_table6960
- GCC_except_table7106
- GCC_except_table724
- GCC_except_table729
- GCC_except_table730
- GCC_except_table731
- GCC_except_table732
- GCC_except_table745
- GCC_except_table753
- GCC_except_table7560
- GCC_except_table7567
- GCC_except_table7571
- GCC_except_table7572
- GCC_except_table7573
- GCC_except_table7574
- GCC_except_table7577
- GCC_except_table7586
- GCC_except_table7591
- GCC_except_table7592
- GCC_except_table7593
- GCC_except_table7598
- GCC_except_table7600
- GCC_except_table7601
- GCC_except_table7606
- GCC_except_table7634
- GCC_except_table7635
- GCC_except_table7637
- GCC_except_table7639
- GCC_except_table7644
- GCC_except_table7650
- GCC_except_table7652
- GCC_except_table766
- GCC_except_table7660
- GCC_except_table7664
- GCC_except_table7666
- GCC_except_table7668
- GCC_except_table7688
- GCC_except_table7689
- GCC_except_table770
- GCC_except_table771
- GCC_except_table7872
- GCC_except_table7874
- GCC_except_table798
- GCC_except_table803
- GCC_except_table806
- GCC_except_table8096
- GCC_except_table8101
- GCC_except_table8102
- GCC_except_table8107
- GCC_except_table8121
- GCC_except_table8122
- GCC_except_table814
- GCC_except_table819
- GCC_except_table821
- GCC_except_table823
- GCC_except_table8236
- GCC_except_table8238
- GCC_except_table8242
- GCC_except_table8246
- GCC_except_table8284
- GCC_except_table8287
- GCC_except_table8288
- GCC_except_table8291
- GCC_except_table8294
- GCC_except_table8296
- GCC_except_table8297
- GCC_except_table8298
- GCC_except_table8301
- GCC_except_table8310
- GCC_except_table8312
- GCC_except_table8313
- GCC_except_table8314
- GCC_except_table8315
- GCC_except_table832
- GCC_except_table8321
- GCC_except_table834
- GCC_except_table8352
- GCC_except_table841
- GCC_except_table8473
- GCC_except_table8474
- GCC_except_table8475
- GCC_except_table8476
- GCC_except_table8478
- GCC_except_table8479
- GCC_except_table8484
- GCC_except_table8486
- GCC_except_table8488
- GCC_except_table8491
- GCC_except_table8494
- GCC_except_table8497
- GCC_except_table8498
- GCC_except_table850
- GCC_except_table8501
- GCC_except_table8504
- GCC_except_table8511
- GCC_except_table8513
- GCC_except_table8514
- GCC_except_table8516
- GCC_except_table8522
- GCC_except_table8524
- GCC_except_table8526
- GCC_except_table8527
- GCC_except_table8528
- GCC_except_table8537
- GCC_except_table8538
- GCC_except_table8539
- GCC_except_table8540
- GCC_except_table8546
- GCC_except_table8552
- GCC_except_table8553
- GCC_except_table8556
- GCC_except_table8557
- GCC_except_table8559
- GCC_except_table8563
- GCC_except_table8564
- GCC_except_table8572
- GCC_except_table8574
- GCC_except_table8591
- GCC_except_table8598
- GCC_except_table8601
- GCC_except_table8604
- GCC_except_table8628
- GCC_except_table863
- GCC_except_table8634
- GCC_except_table8635
- GCC_except_table8637
- GCC_except_table8645
- GCC_except_table8647
- GCC_except_table8649
- GCC_except_table8653
- GCC_except_table8656
- GCC_except_table8657
- GCC_except_table8660
- GCC_except_table8675
- GCC_except_table868
- GCC_except_table8755
- GCC_except_table8757
- GCC_except_table8764
- GCC_except_table8765
- GCC_except_table8766
- GCC_except_table8767
- GCC_except_table8768
- GCC_except_table8769
- GCC_except_table8770
- GCC_except_table8776
- GCC_except_table8780
- GCC_except_table8781
- GCC_except_table8784
- GCC_except_table8789
- GCC_except_table8791
- GCC_except_table8792
- GCC_except_table8801
- GCC_except_table8803
- GCC_except_table8805
- GCC_except_table8894
- GCC_except_table8895
- GCC_except_table8896
- GCC_except_table8897
- GCC_except_table8900
- GCC_except_table8901
- GCC_except_table8905
- GCC_except_table8906
- GCC_except_table8911
- GCC_except_table8912
- GCC_except_table8913
- GCC_except_table8914
- GCC_except_table8919
- GCC_except_table8923
- GCC_except_table8925
- GCC_except_table8975
- GCC_except_table8977
- GCC_except_table8978
- GCC_except_table910
- GCC_except_table914
- GCC_except_table915
- GCC_except_table917
- GCC_except_table9305
- GCC_except_table9314
- GCC_except_table9317
- GCC_except_table9318
- GCC_except_table9319
- GCC_except_table9320
- GCC_except_table9321
- GCC_except_table9325
- GCC_except_table9326
- GCC_except_table9329
- GCC_except_table935
- GCC_except_table936
- GCC_except_table9458
- GCC_except_table9465
- GCC_except_table9466
- GCC_except_table9487
- GCC_except_table9498
- GCC_except_table9566
- GCC_except_table9567
- GCC_except_table9572
- GCC_except_table9573
- GCC_except_table9574
- GCC_except_table9575
- GCC_except_table958
- GCC_except_table9602
- GCC_except_table9628
- GCC_except_table9643
- GCC_except_table9647
- GCC_except_table967
- GCC_except_table9672
- GCC_except_table9673
- GCC_except_table9674
- GCC_except_table9676
- GCC_except_table9678
- GCC_except_table9680
- GCC_except_table9681
- GCC_except_table9686
- GCC_except_table969
- GCC_except_table9691
- GCC_except_table9693
- GCC_except_table9694
- GCC_except_table9695
- GCC_except_table9697
- GCC_except_table9710
- GCC_except_table9712
- GCC_except_table9722
- GCC_except_table9724
- GCC_except_table9725
- GCC_except_table9727
- GCC_except_table9728
- GCC_except_table9746
- GCC_except_table976
- GCC_except_table9791
- GCC_except_table980
- GCC_except_table9813
- GCC_except_table9814
- GCC_except_table9816
- GCC_except_table9818
- GCC_except_table986
- GCC_except_table987
- GCC_except_table9896
- GCC_except_table991
- GCC_except_table995
- GCC_except_table996
- GCC_except_table997
- __ZN2CA11Transaction5LevelD2Ev
- __ZN2CA12WindowServer11IOMFBServer27forward_frame_info_callbackEjPK14__CFDictionaryRKNS0_12IOMFBDisplay9FrameInfoEyy
- __ZN2CA12WindowServer12IOMFBDisplay38recompute_server_frame_interval_lockedEv
- __ZN2CA12WindowServer6SILMgr15end_swap_regionEPbdb
- __ZN2CA12WindowServer6SILMgr20turn_off_all_regionsEbPNSt3__15arrayINS1_11RegionStateELm4EEEPb
- __ZN2CA12WindowServer6SILMgr9set_powerEbb
- __ZN2CA12WindowServer6Server23set_frame_info_callbackEU13block_pointerFvjjyyyyjbbbfffyjbyyfE
- __ZN2CA19FrameRateArbitrator9arbitrateERNSt3__16vectorI20CAFrameIntervalRangeNS1_9allocatorIS3_EEEEPKc
- __ZN2CA3OGL12MetalContext32create_variable_blur_mip_surfaceEPNS0_7SurfaceENS_6BoundsENS_4RectEjjfbNS0_15VarBlurEdgeModeEbbb
- __ZN2CA3OGL3$_28__invokeERNS_4RectEPv
- __ZN2CA3OGL32compute_variable_blur_parametersEjjRKNS_6BoundsEfffb
- __ZN2CA3OGL7Context32create_variable_blur_mip_surfaceEPNS0_7SurfaceENS_6BoundsENS_4RectEjjfbNS0_15VarBlurEdgeModeEbbb
- __ZN2CA6Render21encode_add_begin_timeEPNS0_7EncoderEd
- __ZN2CA6Render27encode_set_transaction_seedEPNS0_7EncoderEjb
- __ZN2CA6Render41encode_set_resize_anchor_content_layer_idEPNS0_7EncoderEm
- __ZN2CA6Render5Fence11Transaction8Observer17activate_and_waitERNSt3__113unordered_setIyNS4_4hashIyEENS4_8equal_toIyEENS4_9allocatorIyEEEERNS5_IjNS6_IjEENS8_IjEENSA_IjEEEE
- __ZN2CA6Render6Update18fullfill_backdropsEPKNS_5ShapeE
- __ZN2CA6Render7Context22schedule_handle_updateEPNS0_6HandleE
- __ZN2CA6Render7Context34set_resize_anchor_content_layer_idEm
- __ZN2CA7Context3refEv
- __ZN2CA7Display21DisplayTimingsControl21server_frame_intervalEy
- __ZN2CA7Display21DisplayTimingsControl25server_compat_quanta_modeEy
- __ZN2CA7Display21DisplayTimingsControl31server_low_latency_eligible_pidEy
- __ZNK2CA6Render10ImageQueue12is_protectedEv
- __ZNSt3__110__function12__value_funcIFvjPN2CA11KTraceEntryEEED2B9fqn220106Ev
- __ZNSt3__114__split_bufferI22CAFrameIntervalRequestRNS_9allocatorIS1_EEE12emplace_backIJRKS1_EEEvDpOT_
- __ZNSt3__16vectorI22CAFrameIntervalRequestNS_9allocatorIS1_EEE26__swap_out_circular_bufferERNS_14__split_bufferIS1_RS3_EEPS1_
- ___block_descriptor_40_e8_32o_e32_v16?0r^{?=IIQQQQIBBBfffQIBQQf}8ls32l8
- ___block_descriptor_40_e8_32o_e65_v112?0I8I12Q16Q24Q32Q40I48B52B56B60f64f68f72Q76I84B88Q92Q100f108ls32l8
CStrings:
+ "  stranded region %u: indicator %u"
+ " (exceeds maximum surface size)"
+ " triggered by process-state(pid=%d)"
+ " triggered by register(pid=%d)"
+ "%s - unexpected filter tag %u"
+ "%s[%d]: %u %u %u%s%s\n"
+ "%s[display %u]: arbitration%s among %ld clients yields min:%u max:%u preferred:%u\n%s"
+ "(experimental-culling)"
+ "(merge-elements)"
+ "(none)"
+ "24B107"
+ "CACoding: IOSurface %zux%zu '%c%c%c%c' -> CGImage surface '%c%c%c%c' (convert=%s)"
+ "CACoding: NOT archiving %zux%zu bpc=%zu components=%s non-color image as EXR: cannot re-tag or convert to linear, keeping PNG (src-colorspace=%@)"
+ "CACoding: archiving %zux%zu src-bpc=%zu src-components=%s non-color image as EXR (%s, src-colorspace=%@)"
+ "CAExternalFrameInfo Display %u\n    APCE:               %f\n    RTPLC Triggered:    %d\n    RTPLC Capping:      %d\n    Nominal Brightness: %f\n    Brightness Scale:   %f\n    Has EDR:            %s\n    Swap Stalled:       %s\n"
+ "CARP: atom reference %u is not described by this recording's atom_table; the property it names was dropped"
+ "CARP: atom_table names %zu atom(s) this process had not interned; they were interned as dynamic atoms and cannot match a layer property"
+ "CARP: stopping commit at payload %u: %s"
+ "CARP: this recording has introduced %zu previously-unknown names, at the %zu limit for one decoder; no further names will be interned and the properties they name are lost"
+ "CA_DISABLE_709_AS_SRGB"
+ "CA_DISABLE_DISPLAY_INFO_SHMEM"
+ "CA_DISABLE_INLINE_SDF_CONTAINMENT_CULL"
+ "CA_DISABLE_VARIABLE_BLUR_ZERO_FILL_EDGES"
+ "CA_ENABLE_50HZ_CADENCE"
+ "CA_FORCE_ALTERNATE_LAYOUT_SNAPSHOT"
+ "CA_FORCE_DISPLAY_INFO_SHMEM"
+ "Client"
+ "Client[display %u]: pid %i register to server %u %u %u"
+ "Client[display %u]: register %u %u %u"
+ "Client[display %u]: registration failed: 0x%x"
+ "Client[display %u]: request_frame_phase_shift failed: 0x%x"
+ "Client[display %u]: unregister %u %u %u"
+ "Client[display %u]: update %u %u %u to %u %u %u"
+ "Display %u Canvas Scaling Req[%.2f, %.2f] over Limit[%.2f, %.2f] DownScaleLimit[DISP:%.2f MSR:%.2f]"
+ "Display %u ignoring forced brightness control while in flipbook"
+ "Display %u layer[%u] '%s' mode=%s bounds=(%g,%g,%g,%g) radius=%g curve=%s disable_res_transition=%d res_transition_strength=%g maskable=%d intersects_contents=%d pinned=%d safe_aperture_positioning=%d"
+ "Display %u power ON while SIL active, resetting cached indicator brightness"
+ "Display ID %u: SIL FBI triggered on power-on, %s"
+ "Display ID %u: SIL power hold armed, client died with SIL power assertion held, holding display power for %gs"
+ "Display ID %u: SIL power hold released (%s, %+.0fms vs deadline)"
+ "FAILED (surface not copied)"
+ "FlipBook::_exit from suspended, skip cancel (swapped %zu)"
+ "Frame Rate Reasons %ld\n"
+ "IOMFBDisplay::update_power_state display_id=%u current_power_state=%i target_power_state=%i new_target_power_state=%i sync=%i raw_power_state=%i power_assertions=%i sil_power_hold=%i"
+ "RangeGroup"
+ "SIL cannot determine the steady deadline for indicator %u kind %u."
+ "SIL cannot query the steady deadline for indicator '%s' on display %p"
+ "SIL failed to query indicator %u remaining steady time for kind %u on display %u: 0x%x"
+ "SIL failed to reach the render server for indicator %u remaining steady time for kind %u"
+ "SIL has no usable manager on display %u, cannot determine the steady deadline for indicator %u\n"
+ "SIL power assertion held"
+ "SILMgr %u fbi_active %d -> %d (swap end 0x%x, client swapped %d)"
+ "SILMgr::set_power %u sync : %u swap_failure_signals_no_indicators : %u"
+ "Server"
+ "Server too many reasons."
+ "Server: too many requests!"
+ "Server[display %u]: enqueuing server frame interval %u at %llu. Now is %llu"
+ "Server[display %u]: invalid interval (from pid %d)"
+ "Server[display %u]: monitored process %d[%s] running: %d, suspended: %d"
+ "Server[display %u]: post_frame_rate_log (reasons)\n%s"
+ "Server[display %u]: post_frame_rate_log (requests)\n%sserver_source_compat_quanta_mode: %i"
+ "Server[display %u]: register_frame_interval_range %u %u %u (%d) from %d[%s]\n%s"
+ "Server[display %u]:%s\n"
+ "Trying to swap stale swap_id - this can lead to lost swaps."
+ "Unsupported override pixel format: %c%c%c%c"
+ "already linear"
+ "alternateLayout"
+ "client returned"
+ "converted to fp16"
+ "displayInfoShmem"
+ "elapsed"
+ "experimentalCulling"
+ "experimental_culling"
+ "failed to create %d x %d ImageOffscreen for layer %p%s\n"
+ "float"
+ "inputZeroFillEdges"
+ "mint commit batch port failed (client=0x%x) [0x%x %s]"
+ "no SIL power assertion"
+ "non-detached render failed with can_update_status 0x%x, render_status 0x%x"
+ "pass-through"
+ "re-tagged linear"
+ "register commit batch failed: %x\n"
+ "turn_off_all_regions: swap-end failed during teardown; delivering SecureIndicatorActiveCount=0 (silmgr %u, stranded_visible %u, swap_id %llu)"
+ "v116@?0I8I12Q16Q24Q32Q40I48B52B56B60f64f68f72Q76I84B88Q92Q100f108B112"
+ "v16@?0r^{?=IIQQQQIBBBfffQIBQQfB}8"
- "\nFrame Rate Reasons %ld\n"
- "!pending.empty ()"
- "%s[%d]: %u %u %u %s%s\n"
- "%sarbitration among %ld clients yields min:%u max:%u preferred:%u\n%s"
- "(merge-elements %g)"
- "24A415"
- "CACoding: archiving %zux%zu bpc=%zu non-color image as EXR (retagged-to-linear=%s)"
- "CAExternalFrameInfo Display %u\n    APCE:               %f\n    RTPLC Triggered:    %d\n    RTPLC Capping:      %d\n    Nominal Brightness: %f\n    Brightness Scale:   %f\n    Has EDR:            %s\n"
- "CAFrameRateClient: "
- "CAFrameRateClient: pid %i register to server %u %u %u for display %u"
- "CAFrameRateClient: register %u %u %u for display %u"
- "CAFrameRateClient: registration failed"
- "CAFrameRateClient: request_frame_phase_shift failed"
- "CAFrameRateClient: unregister %u %u %u for display %u"
- "CAFrameRateClient: update %u %u %u to %u %u %u for display %u"
- "CAFrameRateServer too many reasons."
- "CAFrameRateServer: "
- "CAFrameRateServer: %s\n"
- "CAFrameRateServer: enqueing server frame interval %u for %llu. Now is %llu"
- "CAFrameRateServer: invalid interval"
- "CAFrameRateServer: monitored process %u[%s] running: %d, suspended: %d"
- "CAFrameRateServer: post_frame_rate_log\n%s\nserver_source_compat_quanta_mode: %i\n"
- "CAFrameRateServer: receiving registration %u %u %u%s from %d[%s] for display %u"
- "CAFrameRateServer: register_frame_interval_range %u %u %u (%d) from %d\n%s"
- "CAFrameRateServer: too many requests!"
- "Display %u layer[%u] '%s' mode=%s bounds=(%g,%g,%g,%g) radius=%g curve=%s disable_res_transition=%d res_transition_strength=%g maskable=%d intersects_contents=%d pinned=%d"
- "Display ID %u: dropping out-of-bounds SIL swap for region %u: center [%f %f] half-extent %f"
- "IOMFBDisplay::update_power_state display_id=%u current_power_state=%i target_power_state=%i new_target_power_state=%i sync=%i raw_power_state=%i power_assertions=%i"
- "SILMgr::set_power %u sync : %u"
- "display %u failed to prepare swap surface, error %x, reason %u"
- "no (already linear)"
- "non-detached render failed with can_update_status 0x%x, render_status 0x%x, finish_update retry_reason 0x%llx, clone_retry_status 0x%x"
- "v112@?0I8I12Q16Q24Q32Q40I48B52B56B60f64f68f72Q76I84B88Q92Q100f108"
- "v16@?0r^{?=IIQQQQIBBBfffQIBQQf}8"
```
