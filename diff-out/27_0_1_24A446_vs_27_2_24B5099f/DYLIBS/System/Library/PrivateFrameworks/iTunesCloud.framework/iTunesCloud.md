## iTunesCloud

> `/System/Library/PrivateFrameworks/iTunesCloud.framework/iTunesCloud`

```diff

-4026.110.1.0.0
-  __TEXT.__text: 0x3c9cac
-  __TEXT.__objc_methlist: 0x187cc
-  __TEXT.__const: 0x225e8
+4026.200.21.0.0
+  __TEXT.__text: 0x3cce4c
+  __TEXT.__objc_methlist: 0x189f4
+  __TEXT.__const: 0x225f8
   __TEXT.__dlopen_cstrs: 0x4cf
-  __TEXT.__gcc_except_tab: 0x2b50
-  __TEXT.__cstring: 0x17a42
-  __TEXT.__oslogstring: 0x22336
+  __TEXT.__gcc_except_tab: 0x2b70
+  __TEXT.__cstring: 0x17c74
+  __TEXT.__oslogstring: 0x226ce
   __TEXT.__ustring: 0x8e
-  __TEXT.__unwind_info: 0x6b10
+  __TEXT.__unwind_info: 0x6b78
   __TEXT.__eh_frame: 0x50
   __TEXT.__objc_stubs: 0x0
   __TEXT.__auth_stubs: 0x0
   __TEXT.__objc_classname: 0x0
   __TEXT.__objc_methname: 0x0
   __TEXT.__objc_methtype: 0x0
-  __DATA_CONST.__const: 0x7448
+  __DATA_CONST.__const: 0x74c0
   __DATA_CONST.__objc_classlist: 0xdd0
   __DATA_CONST.__objc_catlist: 0x78
   __DATA_CONST.__objc_protolist: 0x300
   __DATA_CONST.__objc_imageinfo: 0x8
-  __DATA_CONST.__objc_selrefs: 0xa570
+  __DATA_CONST.__objc_selrefs: 0xa688
   __DATA_CONST.__objc_protorefs: 0xc8
   __DATA_CONST.__objc_superrefs: 0xc00
   __DATA_CONST.__objc_arraydata: 0x498
-  __DATA_CONST.__got: 0x1088
-  __AUTH_CONST.__const: 0x18638
-  __AUTH_CONST.__cfstring: 0x18a80
-  __AUTH_CONST.__objc_const: 0x31728
+  __DATA_CONST.__got: 0x1090
+  __AUTH_CONST.__const: 0x18658
+  __AUTH_CONST.__cfstring: 0x18ba0
+  __AUTH_CONST.__objc_const: 0x31ab8
   __AUTH_CONST.__objc_intobj: 0x480
   __AUTH_CONST.__objc_arrayobj: 0x48
   __AUTH_CONST.__objc_dictobj: 0x258
   __AUTH_CONST.__auth_got: 0xa68
   __AUTH_CONST.__auth_ptr: 0x0
-  __AUTH.__objc_data: 0x5640
-  __DATA.__objc_ivar: 0x24a8
-  __DATA.__data: 0x3198
-  __DATA.__bss: 0x540
+  __AUTH.__objc_data: 0x230
+  __DATA.__objc_ivar: 0x24e8
+  __DATA.__data: 0x30c8
+  __DATA.__bss: 0x550
   __DATA.__common: 0xb88
-  __DATA_DIRTY.__objc_data: 0x33e0
-  __DATA_DIRTY.__data: 0x108
+  __DATA_DIRTY.__objc_data: 0x87f0
+  __DATA_DIRTY.__data: 0x1d0
   __DATA_DIRTY.__bss: 0x398
   - /System/Library/Frameworks/AVFAudio.framework/AVFAudio
   - /System/Library/Frameworks/AVFoundation.framework/AVFoundation

   - /usr/lib/libSystem.B.dylib
   - /usr/lib/libobjc.A.dylib
   - /usr/lib/libsqlite3.dylib
-  Functions: 10164
-  Symbols:   17844
+  Functions: 10210
+  Symbols:   17916
   CStrings:  0
 
Symbols:
+ +[ICCloudAPNSChannelPushMessage dateFromISO8601Timestamp:defaultFetchStartSeconds:]
+ +[ICCloudAPNSChannelPushMessage messageWithAPSIncomingMessage:defaultFetchStartSeconds:]
+ +[ICCloudEntityUpdate allUpdatesPaused]
+ +[ICCloudEntityUpdate pushReceivedUpdateWithMessages:]
+ +[ICCloudEntityUpdateRegistrationToken supportsSecureCoding]
+ +[ICCloudServiceStatusMonitor revokeMusicKitUserTokensForAccountDSID:withCompletion:]
+ -[ICCloudAPNSChannelPushMessage hash]
+ -[ICCloudAPNSChannelPushMessage isEqual:]
+ -[ICCloudAPNSChannelRegistrationConfiguration initWithChannelID:entityType:storeID:reason:expectedReleaseDate:lastProcessedGoLiveTimestamp:registrationToken:]
+ -[ICCloudAPNSChannelRegistrationConfiguration lastProcessedGoLiveTimestamp]
+ -[ICCloudAPNSChannelRegistrationConfiguration registrationToken]
+ -[ICCloudChannelRegistrationAvailability _updateCloudChannelConfigurationUsingBag:source:]
+ -[ICCloudChannelRegistrationAvailability maxAllowedCloudChannelRegistrations]
+ -[ICCloudChannelRegistrationAvailability registrationFetchEndOffsetSeconds]
+ -[ICCloudChannelRegistrationAvailability registrationFetchStartOffsetSeconds]
+ -[ICCloudClientAPNSChannelManager _computeChannelStatesForResync]
+ -[ICCloudClientAPNSChannelManager _deliverMessages:forChannelID:group:]
+ -[ICCloudClientAPNSChannelManager _dispatchUpdate:toRegistrationsForChannelIDs:]
+ -[ICCloudClientAPNSChannelManager _postCloudChannelRegistrationConfigurationChanged:]
+ -[ICCloudClientAPNSChannelManager _resumeUpdates]
+ -[ICCloudClientAPNSChannelManager _serverSetupDidComplete]
+ -[ICCloudClientAPNSChannelManager _xpcRegisterChannelState:completion:]
+ -[ICCloudClientAPNSChannelManager _xpcUnregisterToken:completion:]
+ -[ICCloudClientAPNSChannelManager cloudChannelSubscriptionsConfigurationChanged:]
+ -[ICCloudClientAPNSChannelManager invalidateAllRegistrations]
+ -[ICCloudClientAPNSChannelManager monitoredChannelsWereUpdatedWithMessagesByChannelID:completion:]
+ -[ICCloudClientAPNSChannelManager unregisterAllUpdates]
+ -[ICCloudEntityUpdate initWithType:pushMessages:error:channelIDs:unsubscribeReason:resubscribeReason:]
+ -[ICCloudEntityUpdate pushMessages]
+ -[ICCloudEntityUpdateRegistrationToken _UUID]
+ -[ICCloudEntityUpdateRegistrationToken _initWithUUID:]
+ -[ICCloudEntityUpdateRegistrationToken encodeWithCoder:]
+ -[ICCloudEntityUpdateRegistrationToken initWithCoder:]
+ -[ICCloudServiceStatusMonitor initWithUserIdentity:]
+ -[ICDefaults setShouldTreatCloudChannelRegistrationAsDisabled:]
+ -[ICDefaults shouldTreatCloudChannelRegistrationAsDisabled]
+ -[ICInAppMessageConfiguration syncEnabled]
+ -[ICInAppMessageManager _performSyncIfEnabledWithCompletion:]
+ -[ICLibraryAuthServiceClientTokenProvider _handleAccountAuthenticationDidFinishNotification]
+ -[ICLibraryAuthServiceClientTokenProvider _shouldIncrementFailureCountForError:]
+ -[ICLibraryAuthServiceClientTokenProvider _updateEntriesForExternalAccountsChanges:]
+ -[ICLibraryAuthServiceClientTokenStatus allowRecoveryRefresh]
+ -[ICLibraryAuthServiceClientTokenStatus failureCount]
+ -[ICLibraryAuthServiceClientTokenStatus setAllowRecoveryRefresh:]
+ -[ICLibraryAuthServiceClientTokenStatus setFailureCount:]
+ -[ICMusicLibraryAuthTokenStatus failureCount]
+ -[ICMusicLibraryAuthTokenStatus setFailureCount:]
+ -[ICURLBag musicChannelSubscriptionsMaxAllowedRegistrations]
+ -[_ICCloudAPNSChannelRegistrationState initWithChannelID:entityType:storeID:reasons:expectedReleaseDate:registrationToken:lastProcessedGoLiveTimestamp:]
+ -[_ICCloudAPNSChannelRegistrationState lastProcessedGoLiveTimestamp]
+ -[_ICCloudAPNSChannelRegistrationState registrationToken]
+ -[_ICCloudUpdateRegistration initWithConfiguration:handler:token:]
+ -[_ICCloudUpdateRegistration lastProcessedGoLiveTimestamp]
+ -[_ICCloudUpdateRegistration setLastProcessedGoLiveTimestamp:]
+ -[_ICCloudUpdateRegistration token]
+ GCC_except_table1032
+ GCC_except_table1040
+ GCC_except_table1128
+ GCC_except_table1154
+ GCC_except_table1206
+ GCC_except_table1210
+ GCC_except_table1212
+ GCC_except_table1214
+ GCC_except_table1286
+ GCC_except_table1380
+ GCC_except_table1579
+ GCC_except_table1592
+ GCC_except_table1850
+ GCC_except_table2034
+ GCC_except_table2063
+ GCC_except_table2078
+ GCC_except_table2118
+ GCC_except_table2230
+ GCC_except_table2245
+ GCC_except_table2294
+ GCC_except_table2296
+ GCC_except_table2302
+ GCC_except_table2309
+ GCC_except_table2337
+ GCC_except_table2352
+ GCC_except_table2359
+ GCC_except_table2364
+ GCC_except_table2367
+ GCC_except_table2380
+ GCC_except_table2457
+ GCC_except_table2466
+ GCC_except_table2469
+ GCC_except_table2472
+ GCC_except_table2475
+ GCC_except_table2477
+ GCC_except_table2488
+ GCC_except_table2490
+ GCC_except_table2507
+ GCC_except_table253
+ GCC_except_table2546
+ GCC_except_table256
+ GCC_except_table2577
+ GCC_except_table2579
+ GCC_except_table2581
+ GCC_except_table2583
+ GCC_except_table274
+ GCC_except_table2937
+ GCC_except_table2982
+ GCC_except_table3130
+ GCC_except_table3147
+ GCC_except_table3157
+ GCC_except_table3181
+ GCC_except_table3191
+ GCC_except_table3289
+ GCC_except_table3568
+ GCC_except_table3572
+ GCC_except_table3590
+ GCC_except_table3601
+ GCC_except_table3620
+ GCC_except_table3660
+ GCC_except_table3674
+ GCC_except_table3787
+ GCC_except_table3947
+ GCC_except_table4112
+ GCC_except_table4154
+ GCC_except_table4254
+ GCC_except_table4262
+ GCC_except_table4264
+ GCC_except_table4268
+ GCC_except_table4274
+ GCC_except_table4281
+ GCC_except_table4300
+ GCC_except_table4303
+ GCC_except_table4482
+ GCC_except_table4534
+ GCC_except_table4538
+ GCC_except_table4541
+ GCC_except_table4546
+ GCC_except_table4610
+ GCC_except_table4652
+ GCC_except_table4656
+ GCC_except_table4658
+ GCC_except_table4726
+ GCC_except_table476
+ GCC_except_table4803
+ GCC_except_table481
+ GCC_except_table4891
+ GCC_except_table4974
+ GCC_except_table5043
+ GCC_except_table5124
+ GCC_except_table5284
+ GCC_except_table5541
+ GCC_except_table5646
+ GCC_except_table5694
+ GCC_except_table5718
+ GCC_except_table5759
+ GCC_except_table5760
+ GCC_except_table5833
+ GCC_except_table5851
+ GCC_except_table6111
+ GCC_except_table6119
+ GCC_except_table6127
+ GCC_except_table6138
+ GCC_except_table6140
+ GCC_except_table6141
+ GCC_except_table6142
+ GCC_except_table6147
+ GCC_except_table6152
+ GCC_except_table6157
+ GCC_except_table6168
+ GCC_except_table6183
+ GCC_except_table6185
+ GCC_except_table6200
+ GCC_except_table6210
+ GCC_except_table6244
+ GCC_except_table6276
+ GCC_except_table6289
+ GCC_except_table6296
+ GCC_except_table6297
+ GCC_except_table6357
+ GCC_except_table6360
+ GCC_except_table6374
+ GCC_except_table6397
+ GCC_except_table6402
+ GCC_except_table6408
+ GCC_except_table6411
+ GCC_except_table6414
+ GCC_except_table6417
+ GCC_except_table6420
+ GCC_except_table6423
+ GCC_except_table6426
+ GCC_except_table6429
+ GCC_except_table6432
+ GCC_except_table6435
+ GCC_except_table6438
+ GCC_except_table6539
+ GCC_except_table6755
+ GCC_except_table6762
+ GCC_except_table6936
+ GCC_except_table6940
+ GCC_except_table6942
+ GCC_except_table6969
+ GCC_except_table7015
+ GCC_except_table7189
+ GCC_except_table7321
+ GCC_except_table7441
+ GCC_except_table7453
+ GCC_except_table7476
+ GCC_except_table7554
+ GCC_except_table7569
+ GCC_except_table7592
+ GCC_except_table7603
+ GCC_except_table763
+ GCC_except_table7647
+ GCC_except_table7648
+ GCC_except_table7649
+ GCC_except_table7650
+ GCC_except_table7651
+ GCC_except_table7692
+ GCC_except_table7710
+ GCC_except_table775
+ GCC_except_table7762
+ GCC_except_table7765
+ GCC_except_table7774
+ GCC_except_table7781
+ GCC_except_table7828
+ GCC_except_table7934
+ GCC_except_table7967
+ GCC_except_table8025
+ GCC_except_table8026
+ GCC_except_table8039
+ GCC_except_table817
+ GCC_except_table8462
+ GCC_except_table8466
+ GCC_except_table8470
+ GCC_except_table8492
+ GCC_except_table8499
+ GCC_except_table8510
+ GCC_except_table8515
+ GCC_except_table8550
+ GCC_except_table8553
+ GCC_except_table8624
+ GCC_except_table8669
+ GCC_except_table8717
+ GCC_except_table8746
+ GCC_except_table8751
+ GCC_except_table8753
+ GCC_except_table8755
+ GCC_except_table8787
+ GCC_except_table8919
+ GCC_except_table8927
+ GCC_except_table8932
+ GCC_except_table8947
+ GCC_except_table8955
+ GCC_except_table8999
+ GCC_except_table9148
+ GCC_except_table9152
+ GCC_except_table9154
+ GCC_except_table9192
+ GCC_except_table9195
+ GCC_except_table9202
+ GCC_except_table9205
+ GCC_except_table931
+ GCC_except_table940
+ GCC_except_table9453
+ GCC_except_table9463
+ GCC_except_table9521
+ GCC_except_table9608
+ GCC_except_table9613
+ GCC_except_table9853
+ _ICCloudChannelRegistrationConfigurationChangedNotification
+ _ICCloudChannelRegistrationEndOffsetSecondsKey
+ _ICCloudChannelRegistrationFetchEndOffsetSeconds
+ _ICCloudChannelRegistrationFetchStartOffsetSeconds
+ _ICCloudChannelRegistrationMaxAllowedSubscriptions
+ _ICCloudChannelRegistrationMaxSubscriptionsKey
+ _ICCloudChannelRegistrationStartOffsetSecondsKey
+ _ICURLBagKeyCloudChannelRegistrationMaxAllowedSubscription
+ _OBJC_IVAR_$_ICCloudAPNSChannelRegistrationConfiguration._lastProcessedGoLiveTimestamp
+ _OBJC_IVAR_$_ICCloudAPNSChannelRegistrationConfiguration._registrationToken
+ _OBJC_IVAR_$_ICCloudChannelRegistrationAvailability._maxAllowedRegistrations
+ _OBJC_IVAR_$_ICCloudChannelRegistrationAvailability._registrationFetchEndOffsetSeconds
+ _OBJC_IVAR_$_ICCloudChannelRegistrationAvailability._registrationFetchStartOffsetSeconds
+ _OBJC_IVAR_$_ICCloudClientAPNSChannelManager._deliveryQueue
+ _OBJC_IVAR_$_ICCloudClientAPNSChannelManager._isInvalidating
+ _OBJC_IVAR_$_ICCloudClientAPNSChannelManager._pauseUpdates
+ _OBJC_IVAR_$_ICCloudClientAPNSChannelManager._registrationsByChannel
+ _OBJC_IVAR_$_ICCloudEntityUpdate._pushMessages
+ _OBJC_IVAR_$_ICCloudServiceStatusMonitor._userIdentity
+ _OBJC_IVAR_$_ICLibraryAuthServiceClientTokenStatus._allowRecoveryRefresh
+ _OBJC_IVAR_$_ICLibraryAuthServiceClientTokenStatus._failureCount
+ _OBJC_IVAR_$_ICMusicLibraryAuthTokenStatus._failureCount
+ _OBJC_IVAR_$__ICCloudAPNSChannelRegistrationState._lastProcessedGoLiveTimestamp
+ _OBJC_IVAR_$__ICCloudAPNSChannelRegistrationState._registrationToken
+ _OBJC_IVAR_$__ICCloudUpdateRegistration._lastProcessedGoLiveTimestamp
+ _OBJC_IVAR_$__ICCloudUpdateRegistration._token
+ __ContentTypeForPayloadValue.sContentTypeDict
+ __ICLogCategoryAPNSChannel
+ __ISO8601DateFormatterWithFractionalSeconds.sFormatter
+ __ISO8601DateFormatterWithFractionalSeconds.sOnceToken
+ __IsDisabledByInternalDefault
+ __OBJC_$_CLASS_PROP_LIST_ICCloudEntityUpdateRegistrationToken
+ __OBJC_$_PROP_LIST_ICCloudEntityUpdateRegistrationToken
+ ___58-[ICCloudClientAPNSChannelManager _serverSetupDidComplete]_block_invoke
+ ___61-[ICInAppMessageManager _performSyncIfEnabledWithCompletion:]_block_invoke
+ ___61-[ICInAppMessageManager _performSyncIfEnabledWithCompletion:]_block_invoke_2
+ ___66-[ICCloudClientAPNSChannelManager _xpcUnregisterToken:completion:]_block_invoke
+ ___71-[ICCloudClientAPNSChannelManager _deliverMessages:forChannelID:group:]_block_invoke
+ ___71-[ICCloudClientAPNSChannelManager _deliverMessages:forChannelID:group:]_block_invoke_2
+ ___71-[ICCloudClientAPNSChannelManager _xpcRegisterChannelState:completion:]_block_invoke
+ ___80-[ICCloudClientAPNSChannelManager _dispatchUpdate:toRegistrationsForChannelIDs:]_block_invoke
+ ___84-[ICLibraryAuthServiceClientTokenProvider _updateEntriesForExternalAccountsChanges:]_block_invoke
+ ___84-[ICLibraryAuthServiceClientTokenProvider _updateEntriesForExternalAccountsChanges:]_block_invoke_2
+ ___85+[ICCloudServiceStatusMonitor revokeMusicKitUserTokensForAccountDSID:withCompletion:]_block_invoke
+ ____ISO8601DateFormatterWithFractionalSeconds_block_invoke
+ ___block_descriptor_48_e8_32r40r_e64_v32?0"NSNumber"8"ICLibraryAuthServiceClientTokenStatus"16^B24lr32l8r40l8
+ ___block_descriptor_48_e8_32s40bs_e49_v24?0"ICInAppMessageConfiguration"8"NSError"16ls32l8s40l8
+ ___block_descriptor_48_e8_32s40bs_e58_v24?0"ICCloudEntityUpdateRegistrationToken"8"NSError"16ls32l8s40l8
+ ___block_descriptor_48_e8_32s40s_e64_v32?0"NSNumber"8"ICLibraryAuthServiceClientTokenStatus"16^B24ls32l8s40l8
+ ___block_descriptor_49_e8_32s40r_e64_v32?0"NSNumber"8"ICLibraryAuthServiceClientTokenStatus"16^B24ls32l8r40l8
+ ___block_descriptor_80_e8_32s40s48s56bs64bs_e58_v24?0"ICCloudEntityUpdateRegistrationToken"8"NSError"16ls32l8s40l8s56l8s48l8s64l8
+ __handleAccountAuthenticationDidFinishNotification
- +[ICCloudAPNSChannelPushMessage dateFromISO8601Timestamp:]
- +[ICCloudAPNSChannelPushMessage messageWithAPSIncomingMessage:]
- -[ICCloudChannelRegistrationAvailability _commitAvailability:source:]
- -[ICCloudClient unregisterUpdatesForChannelID:reason:]
- -[ICCloudClientAPNSChannelManager _snapshotChannelStatesForResync]
- -[ICCloudClientAPNSChannelManager _xpcUpdateReasonsWithState:completion:]
- -[ICCloudClientAPNSChannelManager handleCloudServerSetupCompleted]
- -[ICCloudClientAPNSChannelManager monitoredEntityWasUpdatedWithMessage:]
- -[ICCloudClientAPNSChannelManager unregisterUpdatesForChannelID:reason:]
- -[ICCloudEntityUpdate initWithType:pushMessage:error:channelIDs:unsubscribeReason:resubscribeReason:]
- -[ICCloudEntityUpdateRegistrationToken _initInternal]
- -[ICCloudServiceStatusMonitor requestUserTokenForDeveloperToken:completionHandler:]
- -[ICLibraryAuthServiceClientTokenProvider _shouldStopBackgroundRefreshForError:]
- -[ICLibraryAuthServiceClientTokenProvider _updateEntriesForAccountsChanges]
- -[ICMusicLibraryAuthTokenStatus setShouldExcludeFromBackgroundRefresh:]
- -[_ICCloudUpdateRegistration initWithConfiguration:handler:]
- GCC_except_table1021
- GCC_except_table1029
- GCC_except_table1117
- GCC_except_table1143
- GCC_except_table1195
- GCC_except_table1199
- GCC_except_table1201
- GCC_except_table1203
- GCC_except_table1275
- GCC_except_table1370
- GCC_except_table1569
- GCC_except_table1582
- GCC_except_table1840
- GCC_except_table2024
- GCC_except_table2053
- GCC_except_table2068
- GCC_except_table2108
- GCC_except_table2220
- GCC_except_table2235
- GCC_except_table2284
- GCC_except_table2286
- GCC_except_table2292
- GCC_except_table2299
- GCC_except_table2327
- GCC_except_table2342
- GCC_except_table2347
- GCC_except_table2349
- GCC_except_table2354
- GCC_except_table2370
- GCC_except_table2447
- GCC_except_table2456
- GCC_except_table2459
- GCC_except_table2462
- GCC_except_table2465
- GCC_except_table2467
- GCC_except_table247
- GCC_except_table2478
- GCC_except_table2480
- GCC_except_table2497
- GCC_except_table250
- GCC_except_table2536
- GCC_except_table2567
- GCC_except_table2569
- GCC_except_table2571
- GCC_except_table2573
- GCC_except_table265
- GCC_except_table2923
- GCC_except_table2968
- GCC_except_table3115
- GCC_except_table3132
- GCC_except_table3142
- GCC_except_table3166
- GCC_except_table3176
- GCC_except_table3274
- GCC_except_table3553
- GCC_except_table3557
- GCC_except_table3560
- GCC_except_table3586
- GCC_except_table3605
- GCC_except_table3645
- GCC_except_table3659
- GCC_except_table3772
- GCC_except_table3932
- GCC_except_table4097
- GCC_except_table4139
- GCC_except_table4239
- GCC_except_table4247
- GCC_except_table4249
- GCC_except_table4251
- GCC_except_table4253
- GCC_except_table4255
- GCC_except_table4259
- GCC_except_table4288
- GCC_except_table4467
- GCC_except_table4519
- GCC_except_table4523
- GCC_except_table4526
- GCC_except_table4531
- GCC_except_table4595
- GCC_except_table4637
- GCC_except_table4641
- GCC_except_table4643
- GCC_except_table467
- GCC_except_table4710
- GCC_except_table472
- GCC_except_table4787
- GCC_except_table4875
- GCC_except_table4958
- GCC_except_table5026
- GCC_except_table5107
- GCC_except_table5267
- GCC_except_table5524
- GCC_except_table5629
- GCC_except_table5677
- GCC_except_table5701
- GCC_except_table5742
- GCC_except_table5743
- GCC_except_table5816
- GCC_except_table5834
- GCC_except_table6094
- GCC_except_table6101
- GCC_except_table6109
- GCC_except_table6120
- GCC_except_table6121
- GCC_except_table6122
- GCC_except_table6123
- GCC_except_table6124
- GCC_except_table6129
- GCC_except_table6134
- GCC_except_table6150
- GCC_except_table6165
- GCC_except_table6167
- GCC_except_table6173
- GCC_except_table6182
- GCC_except_table6225
- GCC_except_table6257
- GCC_except_table6270
- GCC_except_table6277
- GCC_except_table6278
- GCC_except_table6338
- GCC_except_table6341
- GCC_except_table6355
- GCC_except_table6378
- GCC_except_table6383
- GCC_except_table6389
- GCC_except_table6392
- GCC_except_table6395
- GCC_except_table6398
- GCC_except_table6401
- GCC_except_table6404
- GCC_except_table6407
- GCC_except_table6410
- GCC_except_table6413
- GCC_except_table6416
- GCC_except_table6419
- GCC_except_table6520
- GCC_except_table6734
- GCC_except_table6741
- GCC_except_table6915
- GCC_except_table6919
- GCC_except_table6921
- GCC_except_table6948
- GCC_except_table6994
- GCC_except_table7167
- GCC_except_table7299
- GCC_except_table7419
- GCC_except_table7431
- GCC_except_table7454
- GCC_except_table7532
- GCC_except_table754
- GCC_except_table7547
- GCC_except_table7570
- GCC_except_table7581
- GCC_except_table7625
- GCC_except_table7626
- GCC_except_table7627
- GCC_except_table7628
- GCC_except_table7629
- GCC_except_table766
- GCC_except_table7670
- GCC_except_table7688
- GCC_except_table7740
- GCC_except_table7743
- GCC_except_table7752
- GCC_except_table7759
- GCC_except_table7806
- GCC_except_table7896
- GCC_except_table7929
- GCC_except_table7987
- GCC_except_table7988
- GCC_except_table8001
- GCC_except_table808
- GCC_except_table8423
- GCC_except_table8427
- GCC_except_table8431
- GCC_except_table8453
- GCC_except_table8460
- GCC_except_table8471
- GCC_except_table8476
- GCC_except_table8511
- GCC_except_table8514
- GCC_except_table8585
- GCC_except_table8630
- GCC_except_table8678
- GCC_except_table8707
- GCC_except_table8712
- GCC_except_table8714
- GCC_except_table8716
- GCC_except_table8748
- GCC_except_table8880
- GCC_except_table8888
- GCC_except_table8893
- GCC_except_table8908
- GCC_except_table8916
- GCC_except_table8960
- GCC_except_table9109
- GCC_except_table9113
- GCC_except_table9115
- GCC_except_table9153
- GCC_except_table9156
- GCC_except_table9163
- GCC_except_table9166
- GCC_except_table920
- GCC_except_table929
- GCC_except_table9407
- GCC_except_table9417
- GCC_except_table9475
- GCC_except_table9562
- GCC_except_table9567
- GCC_except_table9807
- _ICCloudChannelRegistrationAvailabilityDidChangeNotification
- _OBJC_IVAR_$_ICCloudClientAPNSChannelManager._listenerEndpointProvider
- _OBJC_IVAR_$_ICCloudClientAPNSChannelManager._tokensByChannelAndReason
- __ContentTypeForPayloadValue.__contentTypeDict
- ___52-[ICInAppMessageManager _performSyncWithCompletion:]_block_invoke_2
- ___62-[ICCloudClientAPNSChannelManager unregisterUpdatesForTokens:]_block_invoke
- ___64-[ICCloudClientAPNSChannelManager channelRegistrationsDisabled:]_block_invoke
- ___66-[ICCloudClientAPNSChannelManager handleCloudServerSetupCompleted]_block_invoke
- ___72-[ICCloudClientAPNSChannelManager monitoredEntityWasUpdatedWithMessage:]_block_invoke
- ___72-[ICCloudClientAPNSChannelManager unregisterUpdatesForChannelID:reason:]_block_invoke
- ___73-[ICCloudClientAPNSChannelManager _xpcUpdateReasonsWithState:completion:]_block_invoke
- ___75-[ICLibraryAuthServiceClientTokenProvider _updateEntriesForAccountsChanges]_block_invoke
- ___75-[ICLibraryAuthServiceClientTokenProvider _updateEntriesForAccountsChanges]_block_invoke_2
- ___83-[ICCloudClientAPNSChannelManager _tearDownAllRegistrationsWithError:notifyDaemon:]_block_invoke_2
- ___85-[ICCloudServiceStatusMonitor revokeMusicKitUserTokensForAccountDSID:withCompletion:]_block_invoke
- ___block_descriptor_41_e8_32r_e64_v32?0"NSNumber"8"ICLibraryAuthServiceClientTokenStatus"16^B24lr32l8
- ___block_descriptor_56_e8_32s40r48r_e64_v32?0"NSNumber"8"ICLibraryAuthServiceClientTokenStatus"16^B24lr40l8r48l8s32l8
- ___block_descriptor_57_e8_32s40bs48bs_e17_v16?0"NSError"8ls32l8s40l8s48l8
- ___block_descriptor_98_e8_32s40s48s56s64s72s80bs_e5_v8?0ls32l8s40l8s48l8s56l8s64l8s80l8s72l8
```
