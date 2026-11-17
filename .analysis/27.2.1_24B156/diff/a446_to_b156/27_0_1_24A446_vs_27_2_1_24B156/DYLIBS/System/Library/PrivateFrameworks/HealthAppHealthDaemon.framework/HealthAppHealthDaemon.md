## HealthAppHealthDaemon

> `/System/Library/PrivateFrameworks/HealthAppHealthDaemon.framework/HealthAppHealthDaemon`

```diff

-7027.0.72.2.8
-  __TEXT.__text: 0x45da8
-  __TEXT.__objc_methlist: 0x1ddc
-  __TEXT.__const: 0x2180
-  __TEXT.__gcc_except_tab: 0x114
-  __TEXT.__cstring: 0x15a6
-  __TEXT.__oslogstring: 0x23d4
-  __TEXT.__constg_swiftt: 0x934
-  __TEXT.__swift5_typeref: 0x814
-  __TEXT.__swift5_fieldmd: 0x67c
+7027.1.56.2.9
+  __TEXT.__text: 0x49a10
+  __TEXT.__objc_methlist: 0x1f60
+  __TEXT.__const: 0x2250
+  __TEXT.__gcc_except_tab: 0x148
+  __TEXT.__cstring: 0x18e5
+  __TEXT.__oslogstring: 0x2514
+  __TEXT.__constg_swiftt: 0x9bc
+  __TEXT.__swift5_typeref: 0x8b8
+  __TEXT.__swift5_fieldmd: 0x6b8
   __TEXT.__swift5_builtin: 0x3c
-  __TEXT.__swift5_reflstr: 0x598
-  __TEXT.__swift5_assocty: 0x1b0
+  __TEXT.__swift5_reflstr: 0x5a8
+  __TEXT.__swift5_assocty: 0x1b8
   __TEXT.__swift5_proto: 0x174
-  __TEXT.__swift5_types: 0xc0
-  __TEXT.__swift5_capture: 0x14c
+  __TEXT.__swift5_types: 0xc8
+  __TEXT.__swift5_capture: 0x1b8
   __TEXT.__swift5_protos: 0x18
   __TEXT.__swift_as_entry: 0x10
   __TEXT.__swift_as_ret: 0x10
   __TEXT.__swift_as_cont: 0x1c
   __TEXT.__swift5_mpenum: 0x8
-  __TEXT.__unwind_info: 0x13e8
-  __TEXT.__eh_frame: 0x2018
+  __TEXT.__unwind_info: 0x14c8
+  __TEXT.__eh_frame: 0x20f0
   __TEXT.__objc_stubs: 0x0
   __TEXT.__auth_stubs: 0x0
   __TEXT.__objc_classname: 0x0
   __TEXT.__objc_methname: 0x0
   __TEXT.__objc_methtype: 0x0
-  __DATA_CONST.__const: 0x638
-  __DATA_CONST.__objc_classlist: 0x120
+  __DATA_CONST.__const: 0x728
+  __DATA_CONST.__objc_classlist: 0x130
   __DATA_CONST.__objc_catlist: 0x8
-  __DATA_CONST.__objc_protolist: 0x148
+  __DATA_CONST.__objc_protolist: 0x160
   __DATA_CONST.__objc_imageinfo: 0x8
-  __DATA_CONST.__objc_selrefs: 0x13d8
-  __DATA_CONST.__objc_protorefs: 0x58
+  __DATA_CONST.__objc_selrefs: 0x1488
+  __DATA_CONST.__objc_protorefs: 0x68
   __DATA_CONST.__objc_superrefs: 0x80
   __DATA_CONST.__objc_arraydata: 0x8
-  __DATA_CONST.__got: 0x758
-  __AUTH_CONST.__const: 0x1488
-  __AUTH_CONST.__cfstring: 0x900
-  __AUTH_CONST.__objc_const: 0x3068
+  __DATA_CONST.__got: 0x880
+  __AUTH_CONST.__const: 0x1558
+  __AUTH_CONST.__cfstring: 0x960
+  __AUTH_CONST.__objc_const: 0x3280
   __AUTH_CONST.__objc_intobj: 0x18
   __AUTH_CONST.__objc_arrayobj: 0x18
-  __AUTH_CONST.__auth_got: 0xfe0
-  __AUTH_CONST.__auth_ptr: 0x6a8
-  __AUTH.__objc_data: 0x470
-  __AUTH.__data: 0xe8
+  __AUTH_CONST.__auth_got: 0x1100
+  __AUTH_CONST.__auth_ptr: 0x6c8
+  __AUTH.__objc_data: 0x4d8
+  __AUTH.__data: 0x118
   __DATA.__objc_ivar: 0x11c
-  __DATA.__data: 0x1100
+  __DATA.__data: 0x1160
   __DATA.__objc_stublist: 0x8
-  __DATA.__bss: 0x1e90
+  __DATA.__bss: 0x1e20
   __DATA.__common: 0x18
-  __DATA_DIRTY.__objc_data: 0xb88
-  __DATA_DIRTY.__data: 0x930
-  __DATA_DIRTY.__bss: 0xd80
+  __DATA_DIRTY.__objc_data: 0xc98
+  __DATA_DIRTY.__data: 0xa28
+  __DATA_DIRTY.__bss: 0xe00
   __DATA_DIRTY.__common: 0x18
   - /System/Library/Frameworks/CoreFoundation.framework/CoreFoundation
   - /System/Library/Frameworks/CoreServices.framework/CoreServices

   - /usr/lib/swift/libswiftCore.dylib
   - /usr/lib/swift/libswiftCoreAudio.dylib
   - /usr/lib/swift/libswiftCoreFoundation.dylib
+  - /usr/lib/swift/libswiftCoreImage.dylib
   - /usr/lib/swift/libswiftCoreLocation.dylib
   - /usr/lib/swift/libswiftCoreMIDI.dylib
   - /usr/lib/swift/libswiftDispatch.dylib

   - /usr/lib/swift/libswift_Concurrency.dylib
   - /usr/lib/swift/libswiftos.dylib
   - /usr/lib/swift/libswiftsimd.dylib
-  Functions: 1614
-  Symbols:   1442
-  CStrings:  302
+  Functions: 1688
+  Symbols:   1552
+  CStrings:  324
 
Symbols:
+ +[HDHAHealthAppPluginHostConnection sharedConnection]
+ -[HDHAHealthAppPluginHostConnection connectionInvalidated]
+ -[HDHAHealthAppPluginHostConnection exportedInterface]
+ -[HDHAHealthAppPluginHostConnection remoteInterface]
+ -[HDHAHealthAppPluginHostConnection withProxy:]
+ -[HDHealthAppDailyAnalyticsEvent _domainContributedIHAGatedPayloadWithDataSource:]
+ -[HDHealthAppDailyAnalyticsEvent _domainContributedUnrestrictedPayloadWithDataSource:]
+ -[HDHealthAppDailyAnalyticsEvent _gatherPluginPayloadIHAGated:]
+ -[HDHealthAppDailyAnalyticsEvent _mergePluginPayload:into:]
+ -[HDHealthAppDailyAnalyticsEvent _payloadGatherer]
+ -[HDHealthAppDailyAnalyticsEvent pluginPayloadTimeout]
+ -[HDHealthAppDailyAnalyticsEvent setPluginPayloadTimeout:]
+ -[HDHealthAppDailyAnalyticsEvent setUnitTest_payloadGatherer:]
+ -[HDHealthAppDailyAnalyticsEvent unitTest_payloadGatherer]
+ -[HDHealthAppProfileExtension _makeNotificationSyncClientWithIdentifier:queueTag:registrationGroup:]
+ -[HDHealthAppProfileExtension _notifyPluginHostIfDatabaseWasRecreated:]
+ -[HDHealthAppProfileExtension initWithProfile:registrationCompleteHandler:]
+ GCC_except_table15
+ GCC_except_table8
+ _HDSampleEntityPredicateForStartDate
+ _HKCategoryTypeIdentifierAbdominalCramps
+ _HKCategoryTypeIdentifierAcne
+ _HKCategoryTypeIdentifierAppetiteChanges
+ _HKCategoryTypeIdentifierBloating
+ _HKCategoryTypeIdentifierBreastPain
+ _HKCategoryTypeIdentifierCervicalMucusQuality
+ _HKCategoryTypeIdentifierConstipation
+ _HKCategoryTypeIdentifierContraceptive
+ _HKCategoryTypeIdentifierDiarrhea
+ _HKCategoryTypeIdentifierFatigue
+ _HKCategoryTypeIdentifierHeadache
+ _HKCategoryTypeIdentifierHotFlashes
+ _HKCategoryTypeIdentifierIntermenstrualBleeding
+ _HKCategoryTypeIdentifierLactation
+ _HKCategoryTypeIdentifierLowerBackPain
+ _HKCategoryTypeIdentifierMenstrualFlow
+ _HKCategoryTypeIdentifierMoodChanges
+ _HKCategoryTypeIdentifierNausea
+ _HKCategoryTypeIdentifierOvulationTestResult
+ _HKCategoryTypeIdentifierPelvicPain
+ _HKCategoryTypeIdentifierPregnancy
+ _HKCategoryTypeIdentifierPregnancyTestResult
+ _HKCategoryTypeIdentifierProgesteroneTestResult
+ _HKCategoryTypeIdentifierSexualActivity
+ _HKCategoryTypeIdentifierSleepChanges
+ _OBJC_CLASS_$_HAHDLoggingPinnedContentStateSyncEntity
+ _OBJC_CLASS_$_HDCategorySampleEntity
+ _OBJC_CLASS_$_HDMetadataManager
+ _OBJC_CLASS_$_HDSQLiteCompoundPredicate
+ _OBJC_CLASS_$_HDSQLitePredicate
+ _OBJC_CLASS_$_HDStateOfMindEntity
+ _OBJC_CLASS_$_HKDaemonConnection
+ _OBJC_CLASS_$_HKDaemonProxyProvider
+ _OBJC_CLASS_$__TtC21HealthAppHealthDaemon32PinnedContentStateSyncEntityBase
+ _OBJC_IVAR_$_HDHAHealthAppPluginHostConnection._proxyProvider
+ _OBJC_IVAR_$_HDHealthAppDailyAnalyticsEvent._pluginPayloadTimeout
+ _OBJC_IVAR_$_HDHealthAppDailyAnalyticsEvent._unitTest_payloadGatherer
+ _OBJC_METACLASS_$_HAHDLoggingPinnedContentStateSyncEntity
+ _OBJC_METACLASS_$__TtC21HealthAppHealthDaemon32PinnedContentStateSyncEntityBase
+ _OUTLINED_FUNCTION_4
+ __CLASS_METHODS__TtC21HealthAppHealthDaemon32PinnedContentStateSyncEntityBase
+ __CLASS_PROPERTIES__TtC21HealthAppHealthDaemon32PinnedContentStateSyncEntityBase
+ __DATA_HAHDLoggingPinnedContentStateSyncEntity
+ __DATA__TtC21HealthAppHealthDaemon32PinnedContentStateSyncEntityBase
+ __HKPrivateMetadataKeyWasEnteredFromCycleTracking
+ __INSTANCE_METHODS_HAHDLoggingPinnedContentStateSyncEntity
+ __INSTANCE_METHODS__TtC21HealthAppHealthDaemon32PinnedContentStateSyncEntityBase
+ __METACLASS_DATA_HAHDLoggingPinnedContentStateSyncEntity
+ __METACLASS_DATA__TtC21HealthAppHealthDaemon32PinnedContentStateSyncEntityBase
+ __OBJC_$_CLASS_METHODS_HDHAHealthAppPluginHostConnection
+ __OBJC_$_PROP_LIST_HDHAHealthAppPluginHostConnection
+ __OBJC_$_PROTOCOL_INSTANCE_METHODS_HealthAppDailyAnalyticsContributing
+ __OBJC_$_PROTOCOL_INSTANCE_METHODS_OPT__HKXPCExportable
+ __OBJC_$_PROTOCOL_INSTANCE_METHODS__HKXPCExportable
+ __OBJC_$_PROTOCOL_METHOD_TYPES_HealthAppDailyAnalyticsContributing
+ __OBJC_$_PROTOCOL_METHOD_TYPES__HKXPCExportable
+ __OBJC_$_PROTOCOL_REFS_HealthAppDailyAnalyticsContributing
+ __OBJC_$_PROTOCOL_REFS__HKXPCExportable
+ __OBJC_CLASS_PROTOCOLS_$_HDHAHealthAppPluginHostConnection
+ __OBJC_LABEL_PROTOCOL_$_HealthAppDailyAnalyticsContributing
+ __OBJC_LABEL_PROTOCOL_$__HKXPCExportable
+ __OBJC_PROTOCOL_$_HealthAppDailyAnalyticsContributing
+ __OBJC_PROTOCOL_$__HKXPCExportable
+ __OBJC_PROTOCOL_REFERENCE_$_HealthAppDailyAnalyticsContributing
+ __PROTOCOLS__TtC21HealthAppHealthDaemon32PinnedContentStateSyncEntityBase
+ __PROTOCOLS__TtC21HealthAppHealthDaemon40HealthAppHealthDaemonOrchestrationClient
+ __PROTOCOL_INSTANCE_METHODS__TtP21HealthAppHealthDaemon39HealthAppDailyAnalyticsPayloadGathering_
+ __PROTOCOL_METHOD_TYPES__TtP21HealthAppHealthDaemon39HealthAppDailyAnalyticsPayloadGathering_
+ __PROTOCOL_PROTOCOLS__TtP21HealthAppHealthDaemon39HealthAppDailyAnalyticsPayloadGathering_
+ __PROTOCOL__TtP21HealthAppHealthDaemon39HealthAppDailyAnalyticsPayloadGathering_
+ ___100-[HDHealthAppProfileExtension _makeNotificationSyncClientWithIdentifier:queueTag:registrationGroup:]_block_invoke
+ ___47-[HDHAHealthAppPluginHostConnection withProxy:]_block_invoke
+ ___47-[HDHAHealthAppPluginHostConnection withProxy:]_block_invoke_2
+ ___53+[HDHAHealthAppPluginHostConnection sharedConnection]_block_invoke
+ ___53-[HDHAHealthAppPluginHostConnection synchronousProxy]_block_invoke_2
+ ___59-[HDHealthAppDailyAnalyticsEvent _mergePluginPayload:into:]_block_invoke
+ ___63-[HDHealthAppDailyAnalyticsEvent _gatherPluginPayloadIHAGated:]_block_invoke
+ ___67-[HDHAHealthPluginHostFeedGenerator handleJournaledSharingEntries:]_block_invoke_2
+ ___75-[HDHealthAppProfileExtension initWithProfile:registrationCompleteHandler:]_block_invoke
+ ___block_descriptor_40_e5_v8?0l
+ ___block_descriptor_40_e8_32bs_e8_v16?08ls32l8
+ ___block_descriptor_40_e8_32r_e8_v16?08lr32l8
+ ___block_descriptor_40_e8_32s_e33_v16?0"<HKHealthAppPluginHost>"8ls32l8
+ ___block_descriptor_48_e8_32s40s_e25_v32?0"NSString"816^B24ls32l8s40l8
+ ___block_descriptor_57_e8_32s40s48r_e34_v24?0"NSDictionary"8"NSError"16ls32l8r48l8s40l8
+ ___swift_project_boxed_opaque_existential_0
+ __swift_FORCE_LOAD_$_swiftCoreImage
+ __swift_FORCE_LOAD_$_swiftCoreImage_$_HealthAppHealthDaemon
+ _dispatch_get_global_queue
+ _dispatch_group_create
+ _dispatch_group_enter
+ _dispatch_group_leave
+ _dispatch_group_notify
+ _dispatch_once
+ _objc_release_x1
+ _objc_retainBlock
+ _sharedConnection.onceToken
+ _sharedConnection.sharedConnection
+ _swift_retain_x23
+ _swift_setDeallocating
+ _symbolic $s09HealthAppA6Daemon0aB30DailyAnalyticsPayloadGatheringP
+ _symbolic SDySSypGSg______pSgIeghgg_ s5ErrorP
+ _symbolic SayypG
+ _symbolic So12NSDictionaryCSgSo7NSErrorCSgIeyBhyy_
+ _symbolic _____ 09HealthAppA6Daemon32PinnedContentStateSyncEntityBaseC
+ _symbolic _____ 09HealthAppA6Daemon35LoggingPinnedContentStateSyncEntityC
+ _symbolic _____ So27HDCodablePinnedContentStateC09HealthAppE6DaemonE17SyncSchemaVersionO
+ _symbolic _____XDXMT 09HealthAppA6Daemon0abaC19OrchestrationClientC
+ _symbolic yt
- -[HDHAHealthAppPluginHostConnection dealloc]
- -[HDHAHealthAppPluginHostConnection proxy]
- -[HDHAHealthAppPluginHostConnection resumeIfNecessary]
- -[HDHAHealthPluginHostFeedGenerator healthAppPluginHost]
- GCC_except_table4
- _HKQuantityTypeIdentifierBodyMass
- _HKQuantityTypeIdentifierDietaryWater
- _OBJC_CLASS_$_NSXPCConnection
- _OBJC_IVAR_$_HDHAHealthAppPluginHostConnection._connection
- _OBJC_IVAR_$_HDHAHealthAppPluginHostConnection._lock
- _OBJC_IVAR_$_HDHAHealthAppPluginHostConnection._resumed
- __CLASS_METHODS_HAHDSummaryPinnedContentStateSyncEntity
- __CLASS_PROPERTIES_HAHDSummaryPinnedContentStateSyncEntity
- __PROTOCOLS_HAHDSummaryPinnedContentStateSyncEntity
- ___42-[HDHAHealthAppPluginHostConnection proxy]_block_invoke
- ___47-[HDHealthAppProfileExtension initWithProfile:]_block_invoke
- ___54-[HDHAHealthAppPluginHostConnection resumeIfNecessary]_block_invoke
- ___swift_destroy_boxed_opaque_existential_0Tm
- _symbolic _____ 09HealthAppA6Daemon35SummaryPinnedContentStateSyncEntityC0H13SchemaVersionO
CStrings:
+ " ORDER BY interaction_date DESC, uuid DESC"
+ " must override pinnedContentDomain"
+ "%{public}@: Failed to gather plugin daily analytics payload (ihaGated=%{public}d) with error %{public}@"
+ "%{public}@: Plugin daily analytics payload key %{public}@ is already present in the event payload; dropping the plugin value."
+ "%{public}@: Timed out gathering plugin daily analytics payload (ihaGated=%{public}d)."
+ "CREATE INDEX IF NOT EXISTS idx_HealthAppDatabaseSchema_user_interactions_feature_item_date ON HealthAppDatabaseSchema_user_interactions (feature_identifier, item_identifier, interaction_date)"
+ "Could not read the Health database identifier: %{public}@"
+ "DROP INDEX IF EXISTS idx_HealthAppDatabaseSchema_user_interactions_feature_item"
+ "Health database was recreated, running background generation"
+ "HealthAppHealthDaemon.LastReadyDatabaseIdentifier"
+ "HealthAppHealthDaemon/PinnedContentStateSyncEntityBase.swift"
+ "PinnedContentSyncEntityDomainLogging"
+ "[%{public}s]_%@: Sync complete!"
+ "[%{public}s]_%@: Unable to sync"
+ "[%{public}s]_%@: Unknown sync result: %s"
+ "com.apple.healthappd.launch"
+ "com.apple.healthappd.pluginhost"
+ "feature_identifier = ?"
+ "idx_HealthAppDatabaseSchema_user_interactions_feature_item_date"
+ "interaction_date < ?"
+ "interaction_date >= ?"
+ "interaction_type != ''"
+ "interaction_type IN ("
+ "item_identifier IN ("
+ "offset element "
+ "v16@?0@\"<HKHealthAppPluginHost>\"8"
+ "v16@?0@8"
+ "v24@?0@\"NSDictionary\"8@\"NSError\"16"
+ "v32@?0@\"NSString\"8@16^B24"
- " WHERE feature_identifier = ? AND item_identifier = ?"
- "HDHAHealthAppPluginHostConnection remote proxy interrupted"
- "HDHAHealthAppPluginHostConnection remote proxy invalidated"
- "[%s]_%@: Sync complete!"
- "[%s]_%@: Unable to sync"
- "[%s]_%@: Unknown sync result: %s"
- "idx_HealthAppDatabaseSchema_user_interactions_feature_item"
```
