## MigrationKit

> `/System/Library/PrivateFrameworks/MigrationKit.framework/MigrationKit`

```diff

-1428.2.1.0.0
-  __TEXT.__text: 0x78abd0
-  __TEXT.__objc_methlist: 0x6fcc
-  __TEXT.__const: 0x3baf8
-  __TEXT.__oslogstring: 0x1098c
-  __TEXT.__cstring: 0x1aef1
-  __TEXT.__gcc_except_tab: 0x16b8
-  __TEXT.__constg_swiftt: 0xf984
-  __TEXT.__swift5_typeref: 0xcbc9
-  __TEXT.__swift5_builtin: 0x370
-  __TEXT.__swift5_reflstr: 0xd472
-  __TEXT.__swift5_fieldmd: 0xe7e0
-  __TEXT.__swift5_assocty: 0x2410
-  __TEXT.__swift5_proto: 0x24e0
-  __TEXT.__swift5_types: 0xda0
-  __TEXT.__swift_as_entry: 0x17dc
-  __TEXT.__swift_as_ret: 0x1d0c
-  __TEXT.__swift_as_cont: 0x4270
-  __TEXT.__swift5_capture: 0x4388
-  __TEXT.__swift5_protos: 0x158
+1441.42.1.0.0
+  __TEXT.__text: 0x7c8170
+  __TEXT.__objc_methlist: 0x712c
+  __TEXT.__const: 0x3ced8
+  __TEXT.__oslogstring: 0x110dc
+  __TEXT.__cstring: 0x1bb91
+  __TEXT.__gcc_except_tab: 0x16f8
+  __TEXT.__constg_swiftt: 0x10264
+  __TEXT.__swift5_typeref: 0xcf21
+  __TEXT.__swift5_builtin: 0x384
+  __TEXT.__swift5_reflstr: 0xdd62
+  __TEXT.__swift5_fieldmd: 0xeee4
+  __TEXT.__swift5_assocty: 0x2500
+  __TEXT.__swift5_proto: 0x2560
+  __TEXT.__swift5_types: 0xdec
+  __TEXT.__swift_as_entry: 0x18ec
+  __TEXT.__swift_as_ret: 0x1e20
+  __TEXT.__swift_as_cont: 0x44bc
+  __TEXT.__swift5_capture: 0x44cc
+  __TEXT.__swift5_protos: 0x160
   __TEXT.__swift5_mpenum: 0xdc
   __TEXT.__swift5_types2: 0x8
-  __TEXT.__unwind_info: 0x1a5e0
-  __TEXT.__eh_frame: 0x4ade0
+  __TEXT.__unwind_info: 0x1a728
+  __TEXT.__eh_frame: 0x4cfd0
   __TEXT.__objc_stubs: 0x0
   __TEXT.__auth_stubs: 0x0
   __TEXT.__objc_classname: 0x0
   __TEXT.__objc_methname: 0x0
   __TEXT.__objc_methtype: 0x0
-  __DATA_CONST.__const: 0xbb0
-  __DATA_CONST.__objc_classlist: 0xc68
+  __DATA_CONST.__const: 0xc18
+  __DATA_CONST.__objc_classlist: 0xc80
   __DATA_CONST.__objc_catlist: 0x20
   __DATA_CONST.__objc_protolist: 0x2b8
   __DATA_CONST.__objc_imageinfo: 0x8
   __DATA_CONST.__weak_got: 0x8
-  __DATA_CONST.__objc_selrefs: 0x4d68
+  __DATA_CONST.__objc_selrefs: 0x4eb0
   __DATA_CONST.__objc_protorefs: 0x120
   __DATA_CONST.__objc_superrefs: 0x340
   __DATA_CONST.__objc_arraydata: 0x488
-  __DATA_CONST.__got: 0x23e8
-  __AUTH_CONST.__const: 0x1cf68
-  __AUTH_CONST.__cfstring: 0x5780
-  __AUTH_CONST.__objc_const: 0x1c688
+  __DATA_CONST.__got: 0x2440
+  __AUTH_CONST.__const: 0x1db68
+  __AUTH_CONST.__cfstring: 0x57e0
+  __AUTH_CONST.__objc_const: 0x1ce80
   __AUTH_CONST.__weak_auth_got: 0x18
   __AUTH_CONST.__objc_intobj: 0xcc0
   __AUTH_CONST.__objc_dictobj: 0x28
   __AUTH_CONST.__objc_arrayobj: 0x210
   __AUTH_CONST.__auth_got: 0x35a0
-  __AUTH_CONST.__auth_ptr: 0x2a40
-  __AUTH.__objc_data: 0x7d30
-  __AUTH.__data: 0x17af8
-  __DATA.__objc_ivar: 0x7ec
-  __DATA.__data: 0xe9f8
-  __DATA.__bss: 0x40df0
-  __DATA.__common: 0x1bb0
+  __AUTH_CONST.__auth_ptr: 0x2a98
+  __AUTH.__objc_data: 0x7d98
+  __AUTH.__data: 0x18368
+  __DATA.__objc_ivar: 0x80c
+  __DATA.__data: 0xed20
+  __DATA.__bss: 0x41cb0
+  __DATA.__common: 0x1bb8
   __DATA_DIRTY.__objc_data: 0x50
   __DATA_DIRTY.__bss: 0x10
   - /System/Library/Frameworks/AVFoundation.framework/AVFoundation

   - /System/Library/PrivateFrameworks/ArgumentParserInternal.framework/ArgumentParserInternal
   - /System/Library/PrivateFrameworks/AsyncAlgorithmsInternal.framework/AsyncAlgorithmsInternal
   - /System/Library/PrivateFrameworks/AuthKit.framework/AuthKit
+  - /System/Library/PrivateFrameworks/BackgroundSystemTasks.framework/BackgroundSystemTasks
   - /System/Library/PrivateFrameworks/BiomeLibrary.framework/BiomeLibrary
   - /System/Library/PrivateFrameworks/CacheDelete.framework/CacheDelete
   - /System/Library/PrivateFrameworks/CallHistory.framework/CallHistory

   - /usr/lib/swift/libswift_StringProcessing.dylib
   - /usr/lib/swift/libswiftos.dylib
   - /usr/lib/swift/libswiftsimd.dylib
-  Functions: 26220
-  Symbols:   10423
-  CStrings:  4453
+  Functions: 26827
+  Symbols:   10575
+  CStrings:  4534
 
Symbols:
+ -[MKAPIServer migrator:didImportItemCount:]
+ -[MKAPIServer migrator:willImportItemCount:]
+ -[MKAPIServer migratorDidFinishImportingItems:]
+ -[MKAPIServer progress]
+ -[MKAPIServer resetImportState]
+ -[MKAPIServer updateItemCounts:coalesce:]
+ -[MKMessage isAccountDeclared]
+ -[MKMessage rcsGroupID]
+ -[MKMessage rcsGroupName]
+ -[MKMessage rcsGroupURI]
+ -[MKMessage setIsAccountDeclared:]
+ -[MKMessage setRcsGroupID:]
+ -[MKMessage setRcsGroupName:]
+ -[MKMessage setRcsGroupURI:]
+ -[MKMigrator migratorDidFinishImportingItems]
+ -[MKMigrator migratorDidImportItemCount:]
+ -[MKMigrator migratorWillImportItemCount:]
+ -[MKProgress addCompletedItemCount:]
+ -[MKProgress addCompletedOperationCount:]
+ -[MKProgress addTotalItemCount:]
+ -[MKProgress completedItemCount]
+ -[MKProgress resetItemCounts]
+ -[MKProgress snapCompletedItemCountToTotal]
+ -[MKProgress totalItemCount]
+ GCC_except_table20
+ GCC_except_table37
+ GCC_except_table40
+ GCC_except_table42
+ GCC_except_table43
+ GCC_except_table45
+ GCC_except_table50
+ _AVFoundationErrorDomain
+ _BGSystemTaskSchedulerErrorDomain
+ _NSOSStatusErrorDomain
+ _OBJC_CLASS_$_BGNonRepeatingSystemTaskRequest
+ _OBJC_CLASS_$_BGSystemTaskScheduler
+ _OBJC_IVAR_$_MKAPIServer._itemCountNotificationTime
+ _OBJC_IVAR_$_MKMessage._isAccountDeclared
+ _OBJC_IVAR_$_MKMessage._rcsGroupID
+ _OBJC_IVAR_$_MKMessage._rcsGroupName
+ _OBJC_IVAR_$_MKMessage._rcsGroupURI
+ _OBJC_IVAR_$_MKProgress._completedItemCount
+ _OBJC_IVAR_$_MKProgress._didLogItemCountOvershoot
+ _OBJC_IVAR_$_MKProgress._totalItemCount
+ __DATA__TtC12MigrationKit28CloudAttachmentDownloadEntry
+ __DATA__TtC12MigrationKit28CloudAttachmentDownloadStore
+ __DATA__TtC12MigrationKit28InMemoryCloudDownloadBacklog
+ __IVARS__TtC12MigrationKit28CloudAttachmentDownloadEntry
+ __IVARS__TtC12MigrationKit28CloudAttachmentDownloadStore
+ __IVARS__TtC12MigrationKit28InMemoryCloudDownloadBacklog
+ __METACLASS_DATA__TtC12MigrationKit28CloudAttachmentDownloadEntry
+ __METACLASS_DATA__TtC12MigrationKit28CloudAttachmentDownloadStore
+ __METACLASS_DATA__TtC12MigrationKit28InMemoryCloudDownloadBacklog
+ __PROPERTIES__TtC12MigrationKit18MessageTransformer
+ __PROTOCOL_INSTANCE_METHODS_OPT__TtP12MigrationKit9XPCClient_
+ ___27-[MKMessageMigrator import]_block_invoke_2
+ ___43-[MKAPIServer migrator:didImportItemCount:]_block_invoke
+ ___44-[MKAPIServer migrator:willImportItemCount:]_block_invoke
+ ___47-[MKAPIServer migratorDidFinishImportingItems:]_block_invoke
+ ___block_descriptor_32_e20_v16?0"MKProgress"8l
+ ___block_descriptor_40_e20_v16?0"MKProgress"8l
+ ___block_descriptor_40_e8_32s_e8_v16?0Q8ls32l8
+ ___swift_closure_destructor.142Tm
+ ___swift_closure_destructor.14Tm
+ ___swift_closure_destructor.234Tm
+ ___swift_closure_destructor.23Tm
+ ___swift_closure_destructor.42Tm
+ ___swift_closure_destructor.4Tm
+ ___swift_closure_destructor.6Tm
+ ___swift_get_extra_inhabitant_index.42Tm
+ ___swift_memcpy10_8
+ ___swift_memcpy168_8
+ ___swift_memcpy18_8
+ ___swift_memcpy224_8
+ ___swift_memcpy73_8
+ ___swift_memcpy89_8
+ ___swift_store_extra_inhabitant_index.43Tm
+ _associated conformance 12MigrationKit16TransferEndPhaseOSHAASQ
+ _associated conformance 12MigrationKit16TransferEndPhaseOSLAASQ
+ _associated conformance 12MigrationKit20TransferCancelOriginOSHAASQ
+ _associated conformance 12MigrationKit22AsyncFlattenedSequenceV8IteratorVyx_GScIAA7FailureScI_s5Error
+ _associated conformance 12MigrationKit22AsyncFlattenedSequenceVyxGSciAA0C8IteratorSci_ScI
+ _associated conformance 12MigrationKit28CloudAttachmentDownloadEntryC9SwiftData15PersistentModelAA11Observation10Observable
+ _associated conformance 12MigrationKit28CloudAttachmentDownloadEntryC9SwiftData15PersistentModelAA4RootAdEP_AdE
+ _associated conformance 12MigrationKit28CloudAttachmentDownloadEntryC9SwiftData15PersistentModelAASH
+ _associated conformance 12MigrationKit28CloudAttachmentDownloadEntryC9SwiftData15PersistentModelAAs12Identifiable
+ _associated conformance 12MigrationKit28CloudAttachmentDownloadEntryCSHAASQ
+ _associated conformance 12MigrationKit28CloudAttachmentDownloadEntryCs12IdentifiableAA2IDsADP_SH
+ _associated conformance 12MigrationKit28CloudAttachmentDownloadStoreC9SwiftData10ModelActorAAScA
+ _associated conformance 12MigrationKit9FinalPaneOSHAASQ
+ _associated conformance SC30BGSystemTaskSchedulerErrorCodeLeV10Foundation021_ObjectiveCBridgeableD0SCs0D0
+ _associated conformance SC30BGSystemTaskSchedulerErrorCodeLeV10Foundation13CustomNSErrorSCs0D0
+ _associated conformance SC30BGSystemTaskSchedulerErrorCodeLeV10Foundation21_BridgedStoredNSErrorSC0E0AcDP_8RawValueSYs17FixedWidthInteger
+ _associated conformance SC30BGSystemTaskSchedulerErrorCodeLeV10Foundation21_BridgedStoredNSErrorSC0E0AcDP_AC01_dE8Protocol
+ _associated conformance SC30BGSystemTaskSchedulerErrorCodeLeV10Foundation21_BridgedStoredNSErrorSC0E0AcDP_SY
+ _associated conformance SC30BGSystemTaskSchedulerErrorCodeLeV10Foundation21_BridgedStoredNSErrorSCAC021_ObjectiveCBridgeableD0
+ _associated conformance SC30BGSystemTaskSchedulerErrorCodeLeV10Foundation21_BridgedStoredNSErrorSCAC06CustomI0
+ _associated conformance SC30BGSystemTaskSchedulerErrorCodeLeV10Foundation21_BridgedStoredNSErrorSCSH
+ _associated conformance SC30BGSystemTaskSchedulerErrorCodeLeVSHSCSQ
+ _associated conformance So30BGSystemTaskSchedulerErrorCodeV10Foundation01_dE8ProtocolSC01_D4TypeAcDP_AC21_BridgedStoredNSError
+ _associated conformance So30BGSystemTaskSchedulerErrorCodeV10Foundation01_dE8ProtocolSCSQ
+ _nw_parameters_set_prohibit_parallel_connection_attempts
+ _symbolic $s12MigrationKit18AttestationSigningP
+ _symbolic $s12MigrationKit20CloudDownloadBacklogP
+ _symbolic 13AsyncIteratorSciQz
+ _symbolic 7ElementSciQz
+ _symbolic 7ElementSci_13AsyncIteratorSciQZSg
+ _symbolic 7ElementSci_7FailureSciQZ
+ _symbolic 7ElementSci_AASciQZ
+ _symbolic 7FailureSciQz
+ _symbolic SDy__________G 10Foundation4DataV 12MigrationKit16IdentifierLedger028_89CFD46AC5D91A2AB204A2797A8M3D7ELLV5EntryV
+ _symbolic SS_ShySiGt
+ _symbolic SS______pIeghHrzo_ s5ErrorP
+ _symbolic Say_____G 12MigrationKit17AbandonedDownloadV
+ _symbolic Say_____G 12MigrationKit17CloudDownloadItemV
+ _symbolic Say_____G 12MigrationKit9QueuedRow33_E44C23752F39D400DEAD8B537B5186C2LLV
+ _symbolic ScTySS______pG s5ErrorP
+ _symbolic SiSS______pIeghHyrzo_ s5ErrorP
+ _symbolic So12BGSystemTaskC
+ _symbolic _____ 10Foundation19PropertyListDecoderC
+ _symbolic _____ 10Foundation19PropertyListEncoderC
+ _symbolic _____ 12MigrationKit12StallTracker028_89CFD46AC5D91A2AB204A2797A8K3D7ELLV
+ _symbolic _____ 12MigrationKit15RestartableTask028_89CFD46AC5D91A2AB204A2797A8K3D7ELLV
+ _symbolic _____ 12MigrationKit16IdentifierLedger028_89CFD46AC5D91A2AB204A2797A8K3D7ELLV
+ _symbolic _____ 12MigrationKit16IdentifierLedger028_89CFD46AC5D91A2AB204A2797A8K3D7ELLV5EntryV
+ _symbolic _____ 12MigrationKit16TransferEndPhaseO
+ _symbolic _____ 12MigrationKit17AbandonedDownloadV
+ _symbolic _____ 12MigrationKit17CloudDownloadItemV
+ _symbolic _____ 12MigrationKit17InFlightDownloads028_89CFD46AC5D91A2AB204A2797A8L3D7ELLV
+ _symbolic _____ 12MigrationKit20TransferCancelOriginO
+ _symbolic _____ 12MigrationKit21TransferCancelContextV
+ _symbolic _____ 12MigrationKit22AsyncFlattenedSequenceV
+ _symbolic _____ 12MigrationKit22AsyncFlattenedSequenceV8IteratorV
+ _symbolic _____ 12MigrationKit27AppContentTelemetryBackstopO
+ _symbolic _____ 12MigrationKit28CloudAttachmentDownloadEntryC
+ _symbolic _____ 12MigrationKit28CloudAttachmentDownloadEntryC16_SwiftDataNoTypeV
+ _symbolic _____ 12MigrationKit28CloudAttachmentDownloadStoreC
+ _symbolic _____ 12MigrationKit28InMemoryCloudDownloadBacklogC
+ _symbolic _____ 12MigrationKit9FinalPaneO
+ _symbolic _____ 12MigrationKit9QueuedRow33_E44C23752F39D400DEAD8B537B5186C2LLV
+ _symbolic _____ SC30BGSystemTaskSchedulerErrorCodeLeV
+ _symbolic _____ So30BGSystemTaskSchedulerErrorCodeV
+ _symbolic _____Ieghy_Sg s6UInt64V
+ _symbolic _____IeyBhy_ s6UInt64V
+ _symbolic _____Sg 12MigrationKit17CloudDownloadItemV
+ _symbolic _____Sg 12MigrationKit17PendingAppInstallC16_SwiftDataNoTypeV
+ _symbolic _____Sg 12MigrationKit21TransferCancelContextV
+ _symbolic _____Sg 12MigrationKit9FinalPaneO
+ _symbolic _____Sg 15AppMigrationKit0A7ContentV
+ _symbolic __________Xj l9SwiftData07BackingB0_px5ModelRts_XPXGMq 12MigrationKit28CloudAttachmentDownloadEntryC
+ _symbolic ______p 12MigrationKit18AttestationSigningP
+ _symbolic ______pSg 12MigrationKit20CloudDownloadBacklogP
+ _symbolic _____m 12MigrationKit28CloudAttachmentDownloadStoreC
+ _symbolic _____ySSShySiGG s18_DictionaryStorageC
+ _symbolic _____ySS______p_G Scg8IteratorV s5ErrorP
+ _symbolic _____ySay_____y_____GGG s23_ContiguousArrayStorageC s14PartialKeyPathC 12MigrationKit28CloudAttachmentDownloadEntryC
+ _symbolic _____ySbG 2os21OSAllocatedUnfairLockV
+ _symbolic _____ySiG s11_SetStorageC
+ _symbolic _____ySo7NSErrorCSgG 2os21OSAllocatedUnfairLockV
+ _symbolic _____ySo7NSErrorCSg_____G s13ManagedBufferCsRi__rlE So16os_unfair_lock_sV
+ _symbolic _____y_____G 10Foundation14SortDescriptorV 12MigrationKit28CloudAttachmentDownloadEntryC
+ _symbolic _____y_____G 9SwiftData15FetchDescriptorV 12MigrationKit28CloudAttachmentDownloadEntryC
+ _symbolic _____y_____G s23_ContiguousArrayStorageC 12MigrationKit17AbandonedDownloadV
+ _symbolic _____y_____G s23_ContiguousArrayStorageC 12MigrationKit17CloudDownloadItemV
+ _symbolic _____y_____G s23_ContiguousArrayStorageC 12MigrationKit9QueuedRow33_E44C23752F39D400DEAD8B537B5186C2LLV
+ _symbolic _____y______AAQo_ 9SwiftData15PersistentModelPAAE013createBackingB0QryAaBRd__lFZQO 12MigrationKit28CloudAttachmentDownloadEntryC
+ _symbolic _____y______G 10Foundation20PredicateExpressionsO8VariableV 12MigrationKit28CloudAttachmentDownloadEntryC
+ _symbolic _____y______G 12MigrationKit16AnalyticsPayload33_703A8D8B92D72B2764A7A61BBD4D883ELLC5FieldV AA9FinalPaneO
+ _symbolic _____y______G 9SwiftData6SchemaC5IndexC 12MigrationKit28CloudAttachmentDownloadEntryC
+ _symbolic _____y______QPG 10Foundation9PredicateV 12MigrationKit28CloudAttachmentDownloadEntryC
+ _symbolic _____y______QPGSg 10Foundation9PredicateV 12MigrationKit28CloudAttachmentDownloadEntryC
+ _symbolic _____y__________G s18_DictionaryStorageC 10Foundation4DataV 12MigrationKit16IdentifierLedger028_89CFD46AC5D91A2AB204A2797A8O3D7ELLV5EntryV
+ _symbolic _____y______y______GSiG 10Foundation20PredicateExpressionsO7KeyPathV AC8VariableV 12MigrationKit28CloudAttachmentDownloadEntryC
+ _symbolic _____y______y______y______GSiG_____y_SiGG 10Foundation20PredicateExpressionsO10ComparisonV AC7KeyPathV AC8VariableV 12MigrationKit28CloudAttachmentDownloadEntryC AC5ValueV
+ _symbolic _____y______y______y______G_____SgG_____y_AFGG 10Foundation20PredicateExpressionsO8NotEqualV AC7KeyPathV AC8VariableV 12MigrationKit23AppContentImportMetricsC s6UInt64V AC10NilLiteralV
+ _symbolic _____y______y______y______y______GSSSgG_____y_SSGG_____y_ACy_AF_____SgGAIy_AMGGG 10Foundation20PredicateExpressionsO11ConjunctionV AC5EqualV AC7KeyPathV AC8VariableV 12MigrationKit23AppContentImportMetricsC AC10NilLiteralV AC03NotE0V s6UInt64V
+ _symbolic _____y_____ySaySSGG_____y_____y___________pGG_G s16AsyncMapSequenceV8IteratorV 0A18AlgorithmsInternal0a4SyncC0V 12MigrationKit0A13BoundedStreamC s6ResultOsRi_zRi0_zrlE AH24OSMigrationCalendarEventV s5ErrorP
+ _symbolic _____y_____ySaySSGG_____y_____y_____ySay_____y___________pGGSgGAByALGGGG s16AsyncMapSequenceV 0A18AlgorithmsInternal0a4SyncC0V 12MigrationKit0a9FlattenedC0V s0a7CompactbC0V AF0A13BoundedStreamC s6ResultOsRi_zRi0_zrlE AF15EventAttachmentV s5ErrorP
+ _symbolic _____y_____ySaySSGG_____y_____y_____ySay_____y___________pGGSgGAByALGGG_G s16AsyncMapSequenceV8IteratorV 0A18AlgorithmsInternal0a4SyncC0V 12MigrationKit0a9FlattenedC0V s0a7CompactbC0V AH0A13BoundedStreamC s6ResultOsRi_zRi0_zrlE AH15EventAttachmentV s5ErrorP
+ _symbolic _____y_____ySay_____y___________pGGSgG_____yAGGG s23AsyncCompactMapSequenceV 12MigrationKit0A13BoundedStreamC s6ResultOsRi_zRi0_zrlE AC15EventAttachmentV s5ErrorP 0A18AlgorithmsInternal0a4SyncD0V
+ _symbolic _____y_____y_____GG s23_ContiguousArrayStorageC 10Foundation14SortDescriptorV 12MigrationKit28CloudAttachmentDownloadEntryC
+ _symbolic _____y_____y__________ySay_____GGGG 12MigrationKit22AsyncFlattenedSequenceV s0c3MapE0V 6IMCore12ImportExportO010AttachmentI8IteratorC 0C18AlgorithmsInternal0c4SyncE0V AH0J0V
+ _symbolic _____y_____y__________ySay_____GGGG 12MigrationKit22AsyncFlattenedSequenceV s0c3MapE0V 6IMCore12ImportExportO011ParticipantI8IteratorC 0C18AlgorithmsInternal0c4SyncE0V AH0J0V
+ _symbolic _____y_____y__________ySay_____GGGG 12MigrationKit22AsyncFlattenedSequenceV s0c3MapE0V 6IMCore12ImportExportO012ConversationI8IteratorC 0C18AlgorithmsInternal0c4SyncE0V AH0J0V
+ _symbolic _____y_____y__________ySay_____GGGG 12MigrationKit22AsyncFlattenedSequenceV s0c3MapE0V 6IMCore12ImportExportO07MessageI8IteratorC 0C18AlgorithmsInternal0c4SyncE0V AH0J0V
+ _symbolic _____y_____y__________ySay_____GGG_G 12MigrationKit22AsyncFlattenedSequenceV8IteratorV s0c3MapE0V 6IMCore12ImportExportO010AttachmentjF0C 0C18AlgorithmsInternal0c4SyncE0V AJ0K0V
+ _symbolic _____y_____y__________ySay_____GGG_G 12MigrationKit22AsyncFlattenedSequenceV8IteratorV s0c3MapE0V 6IMCore12ImportExportO011ParticipantjF0C 0C18AlgorithmsInternal0c4SyncE0V AJ0K0V
+ _symbolic _____y_____y__________ySay_____GGG_G 12MigrationKit22AsyncFlattenedSequenceV8IteratorV s0c3MapE0V 6IMCore12ImportExportO012ConversationjF0C 0C18AlgorithmsInternal0c4SyncE0V AJ0K0V
+ _symbolic _____y_____y__________ySay_____GGG_G 12MigrationKit22AsyncFlattenedSequenceV8IteratorV s0c3MapE0V 6IMCore12ImportExportO07MessagejF0C 0C18AlgorithmsInternal0c4SyncE0V AJ0K0V
+ _symbolic _____y_____y_____ySaySSGGAAy_____y_____ySay_____y___________pGGSgGACyALGGGGG 12MigrationKit22AsyncFlattenedSequenceV s0c3MapE0V 0C18AlgorithmsInternal0c4SyncE0V s0c7CompactfE0V AA0C13BoundedStreamC s6ResultOsRi_zRi0_zrlE AA15EventAttachmentV s5ErrorP
+ _symbolic _____y_____y_____ySaySSGG_____y_____y___________pGGGG 12MigrationKit22AsyncFlattenedSequenceV s0c3MapE0V 0C18AlgorithmsInternal0c4SyncE0V AA0C13BoundedStreamC s6ResultOsRi_zRi0_zrlE AA24OSMigrationCalendarEventV s5ErrorP
+ _symbolic _____y_____y_____ySaySSGG_____y_____y___________pGGG_G 12MigrationKit22AsyncFlattenedSequenceV8IteratorV s0c3MapE0V 0C18AlgorithmsInternal0c4SyncE0V AA0C13BoundedStreamC s6ResultOsRi_zRi0_zrlE AA24OSMigrationCalendarEventV s5ErrorP
+ _symbolic _____y_____y_____ySaySSGG_____y_____y_____ySay_____y___________pGGSgGACyAMGGGG_G 12MigrationKit22AsyncFlattenedSequenceV8IteratorV s0c3MapE0V 0C18AlgorithmsInternal0c4SyncE0V AC s0c7CompactgE0V AA0C13BoundedStreamC s6ResultOsRi_zRi0_zrlE AA15EventAttachmentV s5ErrorP
+ _symbolic _____y_____y_____ySay_____y___________pGGSgG_____yAHGGG 12MigrationKit22AsyncFlattenedSequenceV s0c10CompactMapE0V AA0C13BoundedStreamC s6ResultOsRi_zRi0_zrlE AA15EventAttachmentV s5ErrorP 0C18AlgorithmsInternal0c4SyncE0V
+ _symbolic _____y_____y_____ySay_____y___________pGGSgG_____yAHGG_G 12MigrationKit22AsyncFlattenedSequenceV8IteratorV s0c10CompactMapE0V AA0C13BoundedStreamC s6ResultOsRi_zRi0_zrlE AA15EventAttachmentV s5ErrorP 0C18AlgorithmsInternal0c4SyncE0V
+ _symbolic _____yx_G 12MigrationKit22AsyncFlattenedSequenceV8IteratorV
+ _symbolic y_____cSg s6UInt16V
+ _type_layout_string 12MigrationKit12StallTracker028_89CFD46AC5D91A2AB204A2797A8K3D7ELLV
+ _type_layout_string 12MigrationKit15RestartableTask028_89CFD46AC5D91A2AB204A2797A8K3D7ELLV
+ _type_layout_string 12MigrationKit16IdentifierLedger028_89CFD46AC5D91A2AB204A2797A8K3D7ELLV
+ _type_layout_string 12MigrationKit16IdentifierLedger028_89CFD46AC5D91A2AB204A2797A8K3D7ELLV5EntryV
+ _type_layout_string 12MigrationKit17AbandonedDownloadV
+ _type_layout_string 12MigrationKit17InFlightDownloads028_89CFD46AC5D91A2AB204A2797A8L3D7ELLV
+ _type_layout_string 12MigrationKit21TransferCancelContextV
+ _type_layout_string 12MigrationKit9QueuedRow33_E44C23752F39D400DEAD8B537B5186C2LLV
+ _type_layout_string SC30BGSystemTaskSchedulerErrorCodeLeV
- -[MKProgress addCompletedOerationCount:]
- GCC_except_table22
- GCC_except_table23
- GCC_except_table24
- GCC_except_table34
- ___swift_closure_destructor.10Tm
- ___swift_closure_destructor.133Tm
- ___swift_closure_destructor.219Tm
- ___swift_closure_destructor.2Tm
- ___swift_closure_destructor.36Tm
- ___swift_closure_destructor.62Tm
- ___swift_get_extra_inhabitant_index.46Tm
- ___swift_memcpy192_8
- ___swift_memcpy22_8
- ___swift_store_extra_inhabitant_index.47Tm
- _symbolic SDy___________pG 10Foundation4DataV s5ErrorP
- _symbolic Say_____10attachment______8cloudFCItG 6IMCore12ImportExportO10AttachmentV 10Foundation4DataV
- _symbolic _____ 12MigrationKit32MessageCloudAttachmentDownloaderC13ProgressStats028_89CFD46AC5D91A2AB204A2797A8O3D7ELLV
- _symbolic _____ 12MigrationKit32MessageCloudAttachmentDownloaderC13ProgressStats028_89CFD46AC5D91A2AB204A2797A8O3D7ELLV5TallyV
- _symbolic _____10attachment______8cloudFCIt 6IMCore12ImportExportO10AttachmentV 10Foundation4DataV
- _symbolic _____Sg 12MigrationKit31AppContentImportMetricsSendableV
- _symbolic ___________pIeghHnzo_ 12MigrationKit33OSMigrationCloudFileContentUpdateV s5ErrorP
- _symbolic _____y_____10attachment______8cloudFCItG s23_ContiguousArrayStorageC 6IMCore12ImportExportO10AttachmentV 10Foundation4DataV
- _symbolic _____y_____G 2os21OSAllocatedUnfairLockV s5Int64V
- _symbolic _____y__________G s13ManagedBufferCsRi__rlE s5Int64V So16os_unfair_lock_sV
- _symbolic _____y___________pG s18_DictionaryStorageC 10Foundation4DataV s5ErrorP
- _symbolic _____y__________ySay_____GG_G______yAE_Gt s16AsyncMapSequenceV8IteratorV 6IMCore12ImportExportO010AttachmentgD0C 0A18AlgorithmsInternal0a4SyncC0V AG0H0V AlCV
- _symbolic _____y__________ySay_____GG_G______yAE_Gt s16AsyncMapSequenceV8IteratorV 6IMCore12ImportExportO011ParticipantgD0C 0A18AlgorithmsInternal0a4SyncC0V AG0H0V AlCV
- _symbolic _____y__________ySay_____GG_G______yAE_Gt s16AsyncMapSequenceV8IteratorV 6IMCore12ImportExportO012ConversationgD0C 0A18AlgorithmsInternal0a4SyncC0V AG0H0V AlCV
- _symbolic _____y__________ySay_____GG_G______yAE_Gt s16AsyncMapSequenceV8IteratorV 6IMCore12ImportExportO07MessagegD0C 0A18AlgorithmsInternal0a4SyncC0V AG0H0V AlCV
- _symbolic _____y_____ySaySSGG_____y_____y_____ySay_____y___________pGGSgGAByALGGGG s16AsyncMapSequenceV 0A18AlgorithmsInternal0a4SyncC0V AC0a6JoinedC0V s0a7CompactbC0V 12MigrationKit0A13BoundedStreamC s6ResultOsRi_zRi0_zrlE AJ15EventAttachmentV s5ErrorP
- _symbolic _____y_____y__________ySay_____GGGG 23AsyncAlgorithmsInternal0A14JoinedSequenceV s0a3MapE0V 6IMCore12ImportExportO010AttachmentI8IteratorC AA0a4SyncE0V AH0J0V
- _symbolic _____y_____y__________ySay_____GGGG 23AsyncAlgorithmsInternal0A14JoinedSequenceV s0a3MapE0V 6IMCore12ImportExportO011ParticipantI8IteratorC AA0a4SyncE0V AH0J0V
- _symbolic _____y_____y__________ySay_____GGGG 23AsyncAlgorithmsInternal0A14JoinedSequenceV s0a3MapE0V 6IMCore12ImportExportO012ConversationI8IteratorC AA0a4SyncE0V AH0J0V
- _symbolic _____y_____y__________ySay_____GGGG 23AsyncAlgorithmsInternal0A14JoinedSequenceV s0a3MapE0V 6IMCore12ImportExportO07MessageI8IteratorC AA0a4SyncE0V AH0J0V
- _symbolic _____y_____y__________ySay_____GGG_G 23AsyncAlgorithmsInternal0A14JoinedSequenceV8IteratorV s0a3MapE0V 6IMCore12ImportExportO010AttachmentjF0C AA0a4SyncE0V AJ0K0V
- _symbolic _____y_____y__________ySay_____GGG_G 23AsyncAlgorithmsInternal0A14JoinedSequenceV8IteratorV s0a3MapE0V 6IMCore12ImportExportO011ParticipantjF0C AA0a4SyncE0V AJ0K0V
- _symbolic _____y_____y__________ySay_____GGG_G 23AsyncAlgorithmsInternal0A14JoinedSequenceV8IteratorV s0a3MapE0V 6IMCore12ImportExportO012ConversationjF0C AA0a4SyncE0V AJ0K0V
- _symbolic _____y_____y__________ySay_____GGG_G 23AsyncAlgorithmsInternal0A14JoinedSequenceV8IteratorV s0a3MapE0V 6IMCore12ImportExportO07MessagejF0C AA0a4SyncE0V AJ0K0V
- _symbolic _____y_____y__________ySay_____GGG__G 23AsyncAlgorithmsInternal0A14JoinedSequenceV8IteratorV5StateO s0a3MapE0V 6IMCore12ImportExportO010AttachmentkF0C AA0a4SyncE0V AL0L0V
- _symbolic _____y_____y__________ySay_____GGG__G 23AsyncAlgorithmsInternal0A14JoinedSequenceV8IteratorV5StateO s0a3MapE0V 6IMCore12ImportExportO011ParticipantkF0C AA0a4SyncE0V AL0L0V
- _symbolic _____y_____y__________ySay_____GGG__G 23AsyncAlgorithmsInternal0A14JoinedSequenceV8IteratorV5StateO s0a3MapE0V 6IMCore12ImportExportO012ConversationkF0C AA0a4SyncE0V AL0L0V
- _symbolic _____y_____y__________ySay_____GGG__G 23AsyncAlgorithmsInternal0A14JoinedSequenceV8IteratorV5StateO s0a3MapE0V 6IMCore12ImportExportO07MessagekF0C AA0a4SyncE0V AL0L0V
- _symbolic _____y_____y_____ySaySSGGAAy_____y_____ySay_____y___________pGGSgGACyALGGGGG 23AsyncAlgorithmsInternal0A14JoinedSequenceV s0a3MapE0V AA0a4SyncE0V s0a7CompactfE0V 12MigrationKit0A13BoundedStreamC s6ResultOsRi_zRi0_zrlE AJ15EventAttachmentV s5ErrorP
- _symbolic _____y_____y_____ySaySSGG_____y_____y___________pGGGG 23AsyncAlgorithmsInternal0A14JoinedSequenceV s0a3MapE0V AA0a4SyncE0V 12MigrationKit0A13BoundedStreamC s6ResultOsRi_zRi0_zrlE AH24OSMigrationCalendarEventV s5ErrorP
- _symbolic _____y_____y_____ySaySSGG_____y_____y___________pGGG_G 23AsyncAlgorithmsInternal0A14JoinedSequenceV8IteratorV s0a3MapE0V AA0a4SyncE0V 12MigrationKit0A13BoundedStreamC s6ResultOsRi_zRi0_zrlE AJ24OSMigrationCalendarEventV s5ErrorP
- _symbolic _____y_____y_____ySaySSGG_____y_____y___________pGGG__G 23AsyncAlgorithmsInternal0A14JoinedSequenceV8IteratorV5StateO s0a3MapE0V AA0a4SyncE0V 12MigrationKit0A13BoundedStreamC s6ResultOsRi_zRi0_zrlE AL24OSMigrationCalendarEventV s5ErrorP
- _symbolic _____y_____y_____ySaySSGG_____y_____y_____ySay_____y___________pGGSgGACyAMGGGG_G 23AsyncAlgorithmsInternal0A14JoinedSequenceV8IteratorV s0a3MapE0V AA0a4SyncE0V AC s0a7CompactgE0V 12MigrationKit0A13BoundedStreamC s6ResultOsRi_zRi0_zrlE AL15EventAttachmentV s5ErrorP
- _symbolic _____y_____y_____ySaySSGG_____y_____y_____ySay_____y___________pGGSgGACyAMGGGG__G 23AsyncAlgorithmsInternal0A14JoinedSequenceV8IteratorV5StateO s0a3MapE0V AA0a4SyncE0V AC s0a7CompacthE0V 12MigrationKit0A13BoundedStreamC s6ResultOsRi_zRi0_zrlE AN15EventAttachmentV s5ErrorP
- _symbolic _____y_____y_____ySay_____y___________pGGSgG_____yAHGGG 23AsyncAlgorithmsInternal0A14JoinedSequenceV s0a10CompactMapE0V 12MigrationKit0A13BoundedStreamC s6ResultOsRi_zRi0_zrlE AF15EventAttachmentV s5ErrorP AA0a4SyncE0V
- _symbolic y_____YbcSg 10Foundation3URLV
- _symbolic yyc
- _type_layout_string 12MigrationKit32MessageCloudAttachmentDownloaderC13ProgressStats028_89CFD46AC5D91A2AB204A2797A8O3D7ELLV5TallyV
- _type_layout_string SC7DCErrorLeV
CStrings:
+ " was not shared."
+ "%@ finished importing short of its staged total; snapping the displayed count. completedItemCount=%llu, totalItemCount=%llu, shortfall=%llu"
+ "%@ imported more items than it staged; clamping the displayed count. completedItemCount=%llu, count=%llu, totalItemCount=%llu"
+ ") is larger than free space that can be made available"
+ ", is_tester_host="
+ "A backstop wake is already running. Leaving the schedule to it."
+ "AMS request encoding timed out"
+ "API request timed out"
+ "Accept peer attestation without validating it, never contacts Andata"
+ "Armed the app content telemetry backstop"
+ "Cancelled the app content telemetry backstop"
+ "Cloud attachment ("
+ "Cloud attachment download backlog can no longer hand out its pending rows"
+ "Cloud attachment download backlog dropped an item"
+ "Cloud download backlog reports %ld pending item(s) it cannot hand out; discarding them and failing every unsettled identifier"
+ "Cloud download cancelled during backoff for attachment %s"
+ "Context not found for"
+ "Deadline for a single Media API encode or request step, in seconds"
+ "Enables using on on-disk database to track downloading offloaded cloud attachments"
+ "Every pending app-data app installed; leaving their metrics to post-processing"
+ "Failed batch-flushing cloud download backlog inserts; retrying row-by-row"
+ "Failed clearing stale cloud download backlog"
+ "Failed decoding cloud download backlog entry; abandoning"
+ "Failed flushing cloud download backlog row; abandoning"
+ "Failed opening on-disk cloud download store; falling back to in-memory backlog"
+ "Failed removing cloud download backlog rows; leaving them pending"
+ "Failed serializing attachment for cloud download backlog; dropping"
+ "Failed to arm the app content telemetry backstop"
+ "Failed to cancel the app content telemetry backstop"
+ "Failed to compute app data counts; using per-context totals"
+ "Failed to enqueue cloud attachment for download"
+ "Failed to fetch succeeded metrics count"
+ "Failed to fetch unresolved app bundle identifiers"
+ "Failed to register the app content telemetry backstop handler"
+ "Failed to report the backstop pass as expired"
+ "Failed to resolve import metrics"
+ "Failed to resolve the App Store storefront; deferring every app to the static mappings"
+ "Failed to send cloud content update to peer"
+ "Failing %ld cloud attachment(s) larger than the free space that can be made available (%s)"
+ "Maximum attempts to resolve the App Store storefront from the AMS bag before deferring every app to the static mappings"
+ "MigrationKit/AppContentTelemetryBackstop.swift"
+ "MigrationKit/CloudAttachmentDownloadBacklog.swift"
+ "MigrationKit/CloudAttachmentDownloadStore.swift"
+ "No pending import telemetry. Cancelling any schedule."
+ "Peer cancelled: "
+ "Re-arming the app content telemetry backstop for another deadline"
+ "Registered the app content telemetry backstop handler"
+ "Resolving app content rows that never completed. count=%{public}ld"
+ "Resolving app-content metrics for %ld app(s) that will not install"
+ "Seconds before the app content telemetry backstop wakes to send whatever is pending. Lower it to test the wake."
+ "Skipping cloud download enqueue; stale-row clear has not succeeded"
+ "TEST ONLY. Skips recording app content import successes, so metrics rows stay unresolved and only the telemetry backstop can send the batch. Does not affect the real data import."
+ "The app content telemetry backstop is already armed"
+ "The app content telemetry backstop woke"
+ "The backstop could not open the import metrics store"
+ "The backstop could not send the batch. It will retry on the next wake. remainingRows=%{public}ld"
+ "The backstop expired before it could run"
+ "The backstop found no pending import metrics"
+ "The backstop sent the pending batch"
+ "The batch was already sent. Cleaning up the leftover state."
+ "_run(estimation:contexts:onImported:)"
+ "appContentTelemetryBackstopInterval"
+ "appDataDestinationBundleID"
+ "appDataSourceBundleID"
+ "appStoreStorefrontMaxAttempts"
+ "asPeerCancelContext"
+ "attestationSkipValidation"
+ "chat identifier is missing"
+ "cloudAttachmentDownloadUseDatabaseQueue"
+ "com.apple.brm.Android-OS-Migration-Tester"
+ "com.apple.migrationd.appcontent-telemetry-flush"
+ "downloadAttachment(attachment:cloudFCI:)"
+ "encodeAMSRequest() timed out after %{public}s for %{public}s"
+ "extension-identity"
+ "extension-identity|"
+ "failAbandonedItems()"
+ "failStuck(item:)"
+ "failUnreachablePendingItems()"
+ "final_pane"
+ "leaveAppContentMetricsUnresolved"
+ "leaveAppContentMetricsUnresolved is set. Not resolving metrics for %{private}s"
+ "mediaAPIRequestTimeoutSeconds"
+ "performAPIRequest() timed out after %{public}s for %{public}s"
+ "phase → %{public}s"
+ "placeholder-creation"
+ "placeholder-creation|"
+ "preflightSelection(selections:disabledBundleIDs:)"
+ "preflightServer: checking preflight for %ld selections, %ld disabled apps: %{public}s"
+ "purchase request failed, cancelling the batch."
+ "rcs_group_id"
+ "rcs_group_name"
+ "rcs_group_uri"
+ "recordEnqueueFailure(cloudFCI:)"
+ "resolveAppsAPIPath(_:)"
+ "resolved the host app. bundle_id="
+ "resource-import|"
+ "selectedAppCount"
+ "serializedAttachment"
+ "shutdown(state:error:notify:updateState:cancelContext:)"
+ "the eSIM exporter did not implement didUpdateTelemetrySessionID(sessionID:). "
+ "the eSIM importer did not implement didUpdateTelemetrySessionID(sessionID:). "
+ "the host is the Android OS Migration Tester app and will skip eSIM data transfer and complete the current migration."
+ "v16@?0@\"MKProgress\"8"
+ "v16@?0Q8"
+ "⏭️ Accepting Play Integrity token without validating it; not contacting Andata"
+ "\xf0\xe1"
- "<"
- "AMS request encoding timed out after 3 seconds"
- "API request timed out after 3 seconds"
- "Context not found for %s"
- "Deferring cloud download for attachment ("
- "Failed excluding from backup"
- "Failed to fetch metrics for bundleID"
- "Failed to record staging failure telemetry"
- "Failed to record staging failure telemetry for"
- "Failed to send cloud download failure notification to peer"
- "Failed to update import metrics"
- "No existing metrics found to update for bundleID: %s"
- "Updated existing metrics for bundleID: %s"
- "User cancelled migration"
- "_run(estimation:contexts:)"
- "downloadAttachment(attachment:cloudFCI:notifier:)"
- "encodeAMSRequest() timed out for %{public}s"
- "import-incomplete"
- "lastActivityMillis"
- "performAPIRequest() timed out for %{public}s"
- "preflightSelection(selections:)"
- "preflightServer: checking preflight for %ld selections"
- "purchase request failed due to user cancellation."
- "shutdown(state:error:notify:updateState:)"
- "\xf0\xd1"
```
