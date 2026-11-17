## Photos

> `/System/Library/Frameworks/Photos.framework/Photos`

```diff

-912.1.131.0.0
-  __TEXT.__text: 0x2e3c10
-  __TEXT.__objc_methlist: 0x26f6c
-  __TEXT.__const: 0x17e0
+916.57.154.0.0
+  __TEXT.__text: 0x2ede20
+  __TEXT.__objc_methlist: 0x275dc
+  __TEXT.__const: 0x1868
   __TEXT.__dlopen_cstrs: 0x280
-  __TEXT.__constg_swiftt: 0x67c
-  __TEXT.__swift5_typeref: 0x547
+  __TEXT.__constg_swiftt: 0x660
+  __TEXT.__swift5_typeref: 0x5ab
   __TEXT.__swift5_builtin: 0x3c
-  __TEXT.__swift5_reflstr: 0x191
-  __TEXT.__swift5_fieldmd: 0x23c
-  __TEXT.__swift5_assocty: 0xd0
-  __TEXT.__swift5_proto: 0x4c
-  __TEXT.__swift5_types: 0x44
+  __TEXT.__swift5_reflstr: 0x1a1
+  __TEXT.__swift5_fieldmd: 0x220
+  __TEXT.__swift5_assocty: 0x108
+  __TEXT.__swift5_proto: 0x48
+  __TEXT.__swift5_types: 0x40
   __TEXT.__swift5_capture: 0x198
-  __TEXT.__cstring: 0x33122
+  __TEXT.__cstring: 0x34893
   __TEXT.__swift_as_entry: 0x10
   __TEXT.__swift_as_ret: 0x10
   __TEXT.__swift_as_cont: 0x18
-  __TEXT.__oslogstring: 0x24831
+  __TEXT.__oslogstring: 0x25979
   __TEXT.__swift5_protos: 0x8
-  __TEXT.__gcc_except_tab: 0x985c
+  __TEXT.__gcc_except_tab: 0x9a38
   __TEXT.__ustring: 0x1e
-  __TEXT.__unwind_info: 0x97e0
+  __TEXT.__unwind_info: 0x9a18
   __TEXT.__eh_frame: 0x4d8
   __TEXT.__objc_stubs: 0x0
   __TEXT.__auth_stubs: 0x0
   __TEXT.__objc_classname: 0x0
   __TEXT.__objc_methname: 0x0
   __TEXT.__objc_methtype: 0x0
-  __DATA_CONST.__const: 0x90f0
-  __DATA_CONST.__objc_classlist: 0xf40
+  __DATA_CONST.__const: 0x9268
+  __DATA_CONST.__objc_classlist: 0xf80
   __DATA_CONST.__objc_catlist: 0x70
   __DATA_CONST.__objc_protolist: 0x300
   __DATA_CONST.__objc_imageinfo: 0x8
-  __DATA_CONST.__objc_selrefs: 0x14900
+  __DATA_CONST.__objc_selrefs: 0x14cb8
   __DATA_CONST.__objc_protorefs: 0x40
-  __DATA_CONST.__objc_superrefs: 0xc60
-  __DATA_CONST.__objc_arraydata: 0x940
-  __DATA_CONST.__got: 0x2a40
-  __AUTH_CONST.__const: 0x4778
-  __AUTH_CONST.__cfstring: 0x2da60
-  __AUTH_CONST.__objc_const: 0x42728
-  __AUTH_CONST.__objc_intobj: 0x24f0
-  __AUTH_CONST.__objc_arrayobj: 0x7b0
-  __AUTH_CONST.__objc_doubleobj: 0x140
+  __DATA_CONST.__objc_superrefs: 0xc98
+  __DATA_CONST.__objc_arraydata: 0x970
+  __DATA_CONST.__got: 0x2b18
+  __AUTH_CONST.__const: 0x4770
+  __AUTH_CONST.__cfstring: 0x2e380
+  __AUTH_CONST.__objc_const: 0x43448
+  __AUTH_CONST.__objc_intobj: 0x2550
+  __AUTH_CONST.__objc_arrayobj: 0x7c8
+  __AUTH_CONST.__objc_doubleobj: 0x150
   __AUTH_CONST.__objc_dictobj: 0xf0
   __AUTH_CONST.__objc_floatobj: 0x10
-  __AUTH_CONST.__auth_got: 0x1918
-  __AUTH_CONST.__auth_ptr: 0x270
-  __AUTH.__objc_data: 0x7e38
+  __AUTH_CONST.__auth_got: 0x1950
+  __AUTH_CONST.__auth_ptr: 0x310
+  __AUTH.__objc_data: 0x7a28
   __AUTH.__data: 0x3c0
-  __DATA.__objc_ivar: 0x3638
-  __DATA.__data: 0x2c18
+  __DATA.__objc_ivar: 0x36c8
+  __DATA.__data: 0x2c28
   __DATA.__crash_info: 0x148
-  __DATA.__bss: 0x1a68
+  __DATA.__bss: 0x1a08
   __DATA.__common: 0x55
-  __DATA_DIRTY.__objc_data: 0x1a60
+  __DATA_DIRTY.__objc_data: 0x20f0
   __DATA_DIRTY.__data: 0x148
-  __DATA_DIRTY.__bss: 0x120
+  __DATA_DIRTY.__bss: 0x100
   - /System/Library/Frameworks/AVFAudio.framework/AVFAudio
   - /System/Library/Frameworks/AVFoundation.framework/AVFoundation
   - /System/Library/Frameworks/Accounts.framework/Accounts

   - /usr/lib/swift/libswift_Concurrency.dylib
   - /usr/lib/swift/libswiftos.dylib
   - /usr/lib/swift/libswiftsimd.dylib
-  Functions: 15026
-  Symbols:   26084
-  CStrings:  8957
+  Functions: 15211
+  Symbols:   26375
+  CStrings:  9121
 
Symbols:
+ +[PHAmbientPosterBundle _compressBundleAtURL:error:]
+ +[PHAmbientPosterBundle _decompressBundleArchiveAtURL:error:]
+ +[PHAmbientPosterBundle bundleWithURL:error:]
+ +[PHAmbientPosterConfiguration ambientPosterConfigurationFromURL:error:]
+ +[PHAmbientPosterConfiguration ambientPosterConfigurationWithContentsOfURL:error:]
+ +[PHAmbientPosterConfiguration applyConfigurationAtURL:toPhotoLibrary:error:]
+ +[PHAmbientPosterConfiguration supportsSecureCoding]
+ +[PHAmbientPosterSelection posterSelectionFromData:error:]
+ +[PHAmbientPosterSelection supportsSecureCoding]
+ +[PHAsset fetchAllPebblePlaceholderAssetsExcludingAssetsWithIdentifiers:options:]
+ +[PHAsset fetchPebblePlaceholderAssetsWithIdentifiers:options:]
+ +[PHAssetCreationRequest _originalResourceTypeFromAdjustedResourceType:sourceAssetIsLoopingVideo:sourceAssetIsVideo:flattenLivePhoto:]
+ +[PHAssetExportRequest _provenanceRenderURLToShareForAsset:options:fileURLs:]
+ +[PHAssetExportRequest _shouldCombineProvenanceIntoRenderForAsset:options:fileURLs:]
+ +[PHAssetResource _publicMediaDerivativeResourcesFromResources:]
+ +[PHAssetResource assetResourcesForAsset:resourceTypeGroups:]
+ +[PHAssetResource fetchAssetResourcesForAssets:resourceTypeGroups:]
+ +[PHAssetResource fetchAssetResourcesForAssetsArray:resourceTypeGroups:]
+ +[PHAssetResource resources:matchingTypeGroups:]
+ +[PHAssetResource(Private) _isMediaAssetResource:]
+ +[PHAssetResource(Private) _masterThumbnailAssetResourceForAsset:]
+ +[PHAssetResource(Private) assetResourcesForOsMigrationForAsset:]
+ +[PHAssetResourceFetchResult fetchResultWithAssets:resourceTypeGroups:]
+ +[PHCloudFeedEntry fetchEntriesInCollectionShare:filter:earliestDate:options:]
+ +[PHImportAmbientPosterSource _isValidBundle:error:]
+ +[PHPerson(VisionService) cancelPersonSuggestionsOperationWithId:inPhotoLibrary:]
+ +[PHPhotoLibrary angelPhotoLibrary]
+ +[PHPhotoLibrary setAngelPhotoLibrary:error:]
+ +[PHQuery queryForEntriesInCollectionShare:filter:earliestDate:options:]
+ +[PHResourceLocalAvailabilityRequest _shouldAddOriginalAsProvenanceSourceForAsset:shouldStripProvenance:]
+ +[PHSearch ocrTextLinesForAssetUUID:inPhotoLibrary:includeLowConfidenceText:]
+ +[PHSensitiveContentAnalysisUtility sensitiveContentStateForAsset:]
+ +[PHShareCommentChangeRequest changeRequestForShareComment:]
+ -[PHAmbientPosterBundle .cxx_destruct]
+ -[PHAmbientPosterBundle configuration]
+ -[PHAmbientPosterBundle description]
+ -[PHAmbientPosterBundle ingestResourcesIntoPhotoLibrary:error:]
+ -[PHAmbientPosterBundle initWithBundleURL:]
+ -[PHAmbientPosterBundle initWithConfiguration:]
+ -[PHAmbientPosterBundle resourceURLs]
+ -[PHAmbientPosterBundle url]
+ -[PHAmbientPosterBundle writeToDestinationFolderURL:photoLibrary:compress:assetBundleHandler:error:]
+ -[PHAmbientPosterConfiguration .cxx_destruct]
+ -[PHAmbientPosterConfiguration coldStartAssetLocalIdentifiers]
+ -[PHAmbientPosterConfiguration description]
+ -[PHAmbientPosterConfiguration encodeWithCoder:]
+ -[PHAmbientPosterConfiguration initWithCoder:]
+ -[PHAmbientPosterConfiguration initWithPosterSelection:posterType:coldStartAssetLocalIdentifiers:]
+ -[PHAmbientPosterConfiguration initWithPosterSelection:posterType:coldStartAssetLocalIdentifiers:version:]
+ -[PHAmbientPosterConfiguration posterSelection]
+ -[PHAmbientPosterConfiguration posterType]
+ -[PHAmbientPosterConfiguration saveForPhotoLibrary:coldStartAssetHandler:error:]
+ -[PHAmbientPosterConfiguration saveForPhotoLibrary:compress:coldStartAssetHandler:error:]
+ -[PHAmbientPosterConfiguration setColdStartAssetLocalIdentifiers:]
+ -[PHAmbientPosterConfiguration version]
+ -[PHAmbientPosterConfiguration writeToDestinationFolderURL:error:]
+ -[PHAmbientPosterSelection .cxx_destruct]
+ -[PHAmbientPosterSelection assetCloudIdentifiers]
+ -[PHAmbientPosterSelection assetCollectionCloudIdentifiers]
+ -[PHAmbientPosterSelection description]
+ -[PHAmbientPosterSelection encodeToData:]
+ -[PHAmbientPosterSelection encodeWithCoder:]
+ -[PHAmbientPosterSelection frequency]
+ -[PHAmbientPosterSelection hash]
+ -[PHAmbientPosterSelection initWithAssetCloudIdentifiers:frequency:]
+ -[PHAmbientPosterSelection initWithCoder:]
+ -[PHAmbientPosterSelection initWithMemoryType:memoryTitle:memorySubtitle:]
+ -[PHAmbientPosterSelection initWithSharedAlbumCloudIdentifiers:]
+ -[PHAmbientPosterSelection initWithSmartAlbumSubtypes:assetCollectionCloudIdentifiers:sharedAlbumCloudIdentifiers:peopleCloudIdentifiers:socialGroupCloudIdentifiers:frequency:]
+ -[PHAmbientPosterSelection initWithSmartAlbums:memoryType:frequency:mode:memoryTitle:memorySubtitle:smartAlbumSubtypes:assetCollectionCloudIdentifiers:peopleCloudIdentifiers:socialGroupCloudIdentifiers:assetCloudIdentifiers:sharedAlbumCloudIdentifiers:]
+ -[PHAmbientPosterSelection initWithSmartAlbums:peopleCloudIdentifiers:frequency:]
+ -[PHAmbientPosterSelection init]
+ -[PHAmbientPosterSelection isEqual:]
+ -[PHAmbientPosterSelection memorySubtitle]
+ -[PHAmbientPosterSelection memoryTitle]
+ -[PHAmbientPosterSelection memoryType]
+ -[PHAmbientPosterSelection mode]
+ -[PHAmbientPosterSelection peopleCloudIdentifiers]
+ -[PHAmbientPosterSelection setMode:]
+ -[PHAmbientPosterSelection sharedAlbumCloudIdentifiers]
+ -[PHAmbientPosterSelection smartAlbumSubtypes]
+ -[PHAmbientPosterSelection smartAlbums]
+ -[PHAmbientPosterSelection socialGroupCloudIdentifiers]
+ -[PHAsset fetchProcessedProvenanceReplacementWithOptions:]
+ -[PHAssetCreationRequest _creationOptionsPreservingOriginalProvenanceFilenameForResource:]
+ -[PHAssetCreationRequest _shouldCopyLocationDataFromSourceAsset]
+ -[PHAssetCreationRequestBridge _shouldStashCameraJobs]
+ -[PHAssetCreationRequestBridge _stashBatchCameraJobIfNeeded:]
+ -[PHAssetCreationRequestBridge _stashCameraJobIfNeeded:]
+ -[PHAssetCreationRequestPlaceholderSupport _directUploadShareAssetAfterResourceDownloadInPhotoLibrary:]
+ -[PHAssetCreationRequestPlaceholderSupport _retrieveSharedStreamResourcesForSourceAsset:photoLibrary:]
+ -[PHAssetCreationRequestPlaceholderSupport _updateManagedAssetAfterResourceDownload:preservePlaceholderForRetry:]
+ -[PHAssetExportRequestOptions forceRatingMetadataBaking]
+ -[PHAssetExportRequestOptions setForceRatingMetadataBaking:]
+ -[PHAssetExportRequestOptions setShouldExportTitle:]
+ -[PHAssetExportRequestOptions setShouldStripRating:]
+ -[PHAssetExportRequestOptions shouldExportTitle]
+ -[PHAssetExportRequestOptions shouldStripRating]
+ -[PHAssetResource prefetchedMediaMetadata]
+ -[PHAssetResource setPrefetchedMediaMetadata:]
+ -[PHAssetResourceFetchResult initWithAssets:resourceTypeGroups:]
+ -[PHAssetResourceFetchResult typeGroups]
+ -[PHCollectionShare _updateAccessRequestForParticipant:toAcceptanceStatus:completion:]
+ -[PHCollectionShare approveAccessRequestForParticipant:completion:]
+ -[PHCollectionShare blockAccessRequestForParticipant:completion:]
+ -[PHCollectionShare denyAccessRequestForParticipant:completion:]
+ -[PHCollectionShare unblockAccessRequestForParticipant:completion:]
+ -[PHFetchOptions includePebblePlaceholderAssets]
+ -[PHFetchOptions setIncludePebblePlaceholderAssets:]
+ -[PHFindQueryContext fetchLexemeIDs]
+ -[PHImportAmbientPosterSource .cxx_destruct]
+ -[PHImportAmbientPosterSource assetsByProcessingItem:]
+ -[PHImportAmbientPosterSource beginProcessingWithCompletion:]
+ -[PHImportAmbientPosterSource initWithBundle:]
+ -[PHImportAmbientPosterSource name]
+ -[PHImportAmbientPosterSource productKind]
+ -[PHImportAsset rating]
+ -[PHPersonChangeRequest verifyBySelectingInPicker]
+ -[PHPhotoLibrary(OsMigration) _assetBytesForOsMigration]
+ -[PHPhotoLibrary(OsMigration) _thumbnailOnlyAssetBytesForOsMigrationWithGroupedResults:]
+ -[PHPhotoLibrary(OsMigration) estimatedLibrarySizeForOsMigration]
+ -[PHPhotoLibraryCloudStatusObserverCoordinator .cxx_destruct]
+ -[PHPhotoLibraryCloudStatusObserverCoordinator _initializeCPLStatus]
+ -[PHPhotoLibraryCloudStatusObserverCoordinator _processCPLStatusDidChange]
+ -[PHPhotoLibraryCloudStatusObserverCoordinator _publishCloudStatusUpdate:]
+ -[PHPhotoLibraryCloudStatusObserverCoordinator _resetCPLStatus]
+ -[PHPhotoLibraryCloudStatusObserverCoordinator _setupLazyCPLStatusIfNecessary]
+ -[PHPhotoLibraryCloudStatusObserverCoordinator _startObservingCloudPauseNotificationIfNecessary]
+ -[PHPhotoLibraryCloudStatusObserverCoordinator _stopObservingCloudPauseNotification]
+ -[PHPhotoLibraryCloudStatusObserverCoordinator dealloc]
+ -[PHPhotoLibraryCloudStatusObserverCoordinator getCloudStatusWithCompletionHandler:]
+ -[PHPhotoLibraryCloudStatusObserverCoordinator initWithPhotoLibrary:]
+ -[PHPhotoLibraryCloudStatusObserverCoordinator invalidate]
+ -[PHPhotoLibraryCloudStatusObserverCoordinator isWalrusEnabled]
+ -[PHPhotoLibraryCloudStatusObserverCoordinator registerObserver:]
+ -[PHPhotoLibraryCloudStatusObserverCoordinator reset]
+ -[PHPhotoLibraryCloudStatusObserverCoordinator statusDidChange:]
+ -[PHPhotoLibraryCloudStatusObserverCoordinator unregisterObserver:]
+ -[PHPrefetchedMediaMetadata .cxx_destruct]
+ -[PHPrefetchedMediaMetadata data]
+ -[PHPrefetchedMediaMetadata initWithData:type:]
+ -[PHPrefetchedMediaMetadata type]
+ -[PHResourceChooserListResourceInfo isNonRawImage]
+ -[PHResourceRequestReplyGuard deliverOnce:]
+ -[PHResourceRequestReplyGuard hasDelivered]
+ -[PHServerResourceRequestRunner _newProgressWithReplyOnCancellation:]
+ -[PHShareComment isEdited]
+ -[PHShareComment lastEditedDate]
+ -[PHShareCommentChangeRequest .cxx_destruct]
+ -[PHShareCommentChangeRequest applyMutationsToManagedObject:photoLibrary:error:]
+ -[PHShareCommentChangeRequest commentText]
+ -[PHShareCommentChangeRequest encodeToXPCDict:]
+ -[PHShareCommentChangeRequest initWithUUID:objectID:]
+ -[PHShareCommentChangeRequest initWithXPCDict:request:clientAuthorization:]
+ -[PHShareCommentChangeRequest managedEntityName]
+ -[PHShareCommentChangeRequest setCommentText:]
+ -[PHShareParticipantChangeRequest setAcceptanceStatusForTesting:]
+ -[PHSharePost isEdited]
+ -[PHSharePost lastEditedDate]
+ -[PHSharePostChangeRequest applyMutationsToManagedObject:photoLibrary:error:]
+ -[PHSocialGroupChangeRequest verifyBySelectingInPicker]
+ GCC_except_table10007
+ GCC_except_table10009
+ GCC_except_table1009
+ GCC_except_table10100
+ GCC_except_table10191
+ GCC_except_table10417
+ GCC_except_table10418
+ GCC_except_table10419
+ GCC_except_table10420
+ GCC_except_table10421
+ GCC_except_table10422
+ GCC_except_table10423
+ GCC_except_table10424
+ GCC_except_table10425
+ GCC_except_table10426
+ GCC_except_table10427
+ GCC_except_table10428
+ GCC_except_table10429
+ GCC_except_table10430
+ GCC_except_table10431
+ GCC_except_table10432
+ GCC_except_table10433
+ GCC_except_table10434
+ GCC_except_table10435
+ GCC_except_table10436
+ GCC_except_table10437
+ GCC_except_table10438
+ GCC_except_table10439
+ GCC_except_table10440
+ GCC_except_table10441
+ GCC_except_table10442
+ GCC_except_table10443
+ GCC_except_table10444
+ GCC_except_table10445
+ GCC_except_table10446
+ GCC_except_table10447
+ GCC_except_table10448
+ GCC_except_table10449
+ GCC_except_table10450
+ GCC_except_table10451
+ GCC_except_table10452
+ GCC_except_table10453
+ GCC_except_table10454
+ GCC_except_table10455
+ GCC_except_table10456
+ GCC_except_table10457
+ GCC_except_table10458
+ GCC_except_table10459
+ GCC_except_table10460
+ GCC_except_table10461
+ GCC_except_table10462
+ GCC_except_table10463
+ GCC_except_table10464
+ GCC_except_table10465
+ GCC_except_table10466
+ GCC_except_table10467
+ GCC_except_table10468
+ GCC_except_table10469
+ GCC_except_table10470
+ GCC_except_table10471
+ GCC_except_table10472
+ GCC_except_table10473
+ GCC_except_table10474
+ GCC_except_table10475
+ GCC_except_table10476
+ GCC_except_table10477
+ GCC_except_table10478
+ GCC_except_table10479
+ GCC_except_table10480
+ GCC_except_table10481
+ GCC_except_table10482
+ GCC_except_table10483
+ GCC_except_table10484
+ GCC_except_table10485
+ GCC_except_table10486
+ GCC_except_table10487
+ GCC_except_table10488
+ GCC_except_table10489
+ GCC_except_table10600
+ GCC_except_table10609
+ GCC_except_table1061
+ GCC_except_table10610
+ GCC_except_table10611
+ GCC_except_table10612
+ GCC_except_table10613
+ GCC_except_table10614
+ GCC_except_table10615
+ GCC_except_table10626
+ GCC_except_table10677
+ GCC_except_table10678
+ GCC_except_table10679
+ GCC_except_table10680
+ GCC_except_table10681
+ GCC_except_table10691
+ GCC_except_table10709
+ GCC_except_table10710
+ GCC_except_table10712
+ GCC_except_table10713
+ GCC_except_table10714
+ GCC_except_table10715
+ GCC_except_table10716
+ GCC_except_table10717
+ GCC_except_table10718
+ GCC_except_table10755
+ GCC_except_table10756
+ GCC_except_table10760
+ GCC_except_table10780
+ GCC_except_table10785
+ GCC_except_table10867
+ GCC_except_table1088
+ GCC_except_table1092
+ GCC_except_table10960
+ GCC_except_table1101
+ GCC_except_table1103
+ GCC_except_table11128
+ GCC_except_table11147
+ GCC_except_table11150
+ GCC_except_table11151
+ GCC_except_table11177
+ GCC_except_table11179
+ GCC_except_table11269
+ GCC_except_table11297
+ GCC_except_table11434
+ GCC_except_table11438
+ GCC_except_table11838
+ GCC_except_table11995
+ GCC_except_table11998
+ GCC_except_table12004
+ GCC_except_table12012
+ GCC_except_table12016
+ GCC_except_table12018
+ GCC_except_table12022
+ GCC_except_table12028
+ GCC_except_table12134
+ GCC_except_table12154
+ GCC_except_table12156
+ GCC_except_table12158
+ GCC_except_table12160
+ GCC_except_table12195
+ GCC_except_table12244
+ GCC_except_table12251
+ GCC_except_table12253
+ GCC_except_table12255
+ GCC_except_table12261
+ GCC_except_table12298
+ GCC_except_table1237
+ GCC_except_table12429
+ GCC_except_table12455
+ GCC_except_table12467
+ GCC_except_table12509
+ GCC_except_table12511
+ GCC_except_table12524
+ GCC_except_table1253
+ GCC_except_table12629
+ GCC_except_table12633
+ GCC_except_table12674
+ GCC_except_table12678
+ GCC_except_table12687
+ GCC_except_table12688
+ GCC_except_table12695
+ GCC_except_table12733
+ GCC_except_table12740
+ GCC_except_table12772
+ GCC_except_table12777
+ GCC_except_table1280
+ GCC_except_table12919
+ GCC_except_table12922
+ GCC_except_table12928
+ GCC_except_table12930
+ GCC_except_table12970
+ GCC_except_table12989
+ GCC_except_table13000
+ GCC_except_table13062
+ GCC_except_table13065
+ GCC_except_table13073
+ GCC_except_table13079
+ GCC_except_table13081
+ GCC_except_table13146
+ GCC_except_table13224
+ GCC_except_table13228
+ GCC_except_table13232
+ GCC_except_table13270
+ GCC_except_table13295
+ GCC_except_table13302
+ GCC_except_table13372
+ GCC_except_table13376
+ GCC_except_table13378
+ GCC_except_table13462
+ GCC_except_table13475
+ GCC_except_table13569
+ GCC_except_table13636
+ GCC_except_table13842
+ GCC_except_table1389
+ GCC_except_table13921
+ GCC_except_table13963
+ GCC_except_table14012
+ GCC_except_table14022
+ GCC_except_table14042
+ GCC_except_table14057
+ GCC_except_table14085
+ GCC_except_table14087
+ GCC_except_table14100
+ GCC_except_table14102
+ GCC_except_table14104
+ GCC_except_table14123
+ GCC_except_table14269
+ GCC_except_table14280
+ GCC_except_table14307
+ GCC_except_table14313
+ GCC_except_table14329
+ GCC_except_table14399
+ GCC_except_table14401
+ GCC_except_table14447
+ GCC_except_table14449
+ GCC_except_table14476
+ GCC_except_table14480
+ GCC_except_table14481
+ GCC_except_table14493
+ GCC_except_table14510
+ GCC_except_table14513
+ GCC_except_table14667
+ GCC_except_table1478
+ GCC_except_table1570
+ GCC_except_table1595
+ GCC_except_table1641
+ GCC_except_table1716
+ GCC_except_table1814
+ GCC_except_table1915
+ GCC_except_table1919
+ GCC_except_table1939
+ GCC_except_table1944
+ GCC_except_table1948
+ GCC_except_table1958
+ GCC_except_table2149
+ GCC_except_table2153
+ GCC_except_table2155
+ GCC_except_table2157
+ GCC_except_table2159
+ GCC_except_table2161
+ GCC_except_table2163
+ GCC_except_table2166
+ GCC_except_table2173
+ GCC_except_table2175
+ GCC_except_table2177
+ GCC_except_table2189
+ GCC_except_table2221
+ GCC_except_table2223
+ GCC_except_table2225
+ GCC_except_table2227
+ GCC_except_table2229
+ GCC_except_table2231
+ GCC_except_table2233
+ GCC_except_table2245
+ GCC_except_table2247
+ GCC_except_table2249
+ GCC_except_table2254
+ GCC_except_table2256
+ GCC_except_table2258
+ GCC_except_table2260
+ GCC_except_table2262
+ GCC_except_table2265
+ GCC_except_table2267
+ GCC_except_table2270
+ GCC_except_table2272
+ GCC_except_table2274
+ GCC_except_table2302
+ GCC_except_table2304
+ GCC_except_table2307
+ GCC_except_table2310
+ GCC_except_table2419
+ GCC_except_table2424
+ GCC_except_table2439
+ GCC_except_table2451
+ GCC_except_table2489
+ GCC_except_table2660
+ GCC_except_table2673
+ GCC_except_table2701
+ GCC_except_table2716
+ GCC_except_table2735
+ GCC_except_table2745
+ GCC_except_table2783
+ GCC_except_table2788
+ GCC_except_table2850
+ GCC_except_table2953
+ GCC_except_table2964
+ GCC_except_table2966
+ GCC_except_table2972
+ GCC_except_table2980
+ GCC_except_table3012
+ GCC_except_table3090
+ GCC_except_table3095
+ GCC_except_table3103
+ GCC_except_table3112
+ GCC_except_table3124
+ GCC_except_table3130
+ GCC_except_table3135
+ GCC_except_table3258
+ GCC_except_table3262
+ GCC_except_table3265
+ GCC_except_table3332
+ GCC_except_table3340
+ GCC_except_table3375
+ GCC_except_table3379
+ GCC_except_table3384
+ GCC_except_table3512
+ GCC_except_table3549
+ GCC_except_table3555
+ GCC_except_table3558
+ GCC_except_table3572
+ GCC_except_table3578
+ GCC_except_table3581
+ GCC_except_table3586
+ GCC_except_table3590
+ GCC_except_table3601
+ GCC_except_table3606
+ GCC_except_table3617
+ GCC_except_table3618
+ GCC_except_table3635
+ GCC_except_table3644
+ GCC_except_table3741
+ GCC_except_table3747
+ GCC_except_table3768
+ GCC_except_table3770
+ GCC_except_table3772
+ GCC_except_table3819
+ GCC_except_table3847
+ GCC_except_table3880
+ GCC_except_table3898
+ GCC_except_table3900
+ GCC_except_table3903
+ GCC_except_table4066
+ GCC_except_table4100
+ GCC_except_table4110
+ GCC_except_table4125
+ GCC_except_table4128
+ GCC_except_table4130
+ GCC_except_table4163
+ GCC_except_table4168
+ GCC_except_table4169
+ GCC_except_table4436
+ GCC_except_table4443
+ GCC_except_table4474
+ GCC_except_table4500
+ GCC_except_table4505
+ GCC_except_table4510
+ GCC_except_table4521
+ GCC_except_table4525
+ GCC_except_table4547
+ GCC_except_table4560
+ GCC_except_table4561
+ GCC_except_table4621
+ GCC_except_table4948
+ GCC_except_table4958
+ GCC_except_table5020
+ GCC_except_table5022
+ GCC_except_table5026
+ GCC_except_table5028
+ GCC_except_table5031
+ GCC_except_table5101
+ GCC_except_table5106
+ GCC_except_table5136
+ GCC_except_table5266
+ GCC_except_table5270
+ GCC_except_table5629
+ GCC_except_table5658
+ GCC_except_table5665
+ GCC_except_table5712
+ GCC_except_table5731
+ GCC_except_table5743
+ GCC_except_table5755
+ GCC_except_table5757
+ GCC_except_table5783
+ GCC_except_table5788
+ GCC_except_table5791
+ GCC_except_table5793
+ GCC_except_table5800
+ GCC_except_table5809
+ GCC_except_table5813
+ GCC_except_table5822
+ GCC_except_table5826
+ GCC_except_table5865
+ GCC_except_table5898
+ GCC_except_table5924
+ GCC_except_table5928
+ GCC_except_table5932
+ GCC_except_table5954
+ GCC_except_table5962
+ GCC_except_table5976
+ GCC_except_table5979
+ GCC_except_table5982
+ GCC_except_table6005
+ GCC_except_table6055
+ GCC_except_table6064
+ GCC_except_table6106
+ GCC_except_table6141
+ GCC_except_table6147
+ GCC_except_table6151
+ GCC_except_table6162
+ GCC_except_table6193
+ GCC_except_table6222
+ GCC_except_table6249
+ GCC_except_table6251
+ GCC_except_table6265
+ GCC_except_table6335
+ GCC_except_table6413
+ GCC_except_table6418
+ GCC_except_table6423
+ GCC_except_table6581
+ GCC_except_table6584
+ GCC_except_table6598
+ GCC_except_table6623
+ GCC_except_table6633
+ GCC_except_table6636
+ GCC_except_table6675
+ GCC_except_table6712
+ GCC_except_table6714
+ GCC_except_table7114
+ GCC_except_table7134
+ GCC_except_table7147
+ GCC_except_table7160
+ GCC_except_table7179
+ GCC_except_table7210
+ GCC_except_table7213
+ GCC_except_table7215
+ GCC_except_table7217
+ GCC_except_table7219
+ GCC_except_table7228
+ GCC_except_table7277
+ GCC_except_table7291
+ GCC_except_table7329
+ GCC_except_table7331
+ GCC_except_table7370
+ GCC_except_table7663
+ GCC_except_table7688
+ GCC_except_table7695
+ GCC_except_table7711
+ GCC_except_table7713
+ GCC_except_table7714
+ GCC_except_table7715
+ GCC_except_table7716
+ GCC_except_table7717
+ GCC_except_table7718
+ GCC_except_table7729
+ GCC_except_table7730
+ GCC_except_table7731
+ GCC_except_table7888
+ GCC_except_table8108
+ GCC_except_table814
+ GCC_except_table815
+ GCC_except_table8153
+ GCC_except_table816
+ GCC_except_table817
+ GCC_except_table8171
+ GCC_except_table8172
+ GCC_except_table818
+ GCC_except_table820
+ GCC_except_table8232
+ GCC_except_table8254
+ GCC_except_table8258
+ GCC_except_table8265
+ GCC_except_table8319
+ GCC_except_table8525
+ GCC_except_table8527
+ GCC_except_table8574
+ GCC_except_table8614
+ GCC_except_table8618
+ GCC_except_table8620
+ GCC_except_table8622
+ GCC_except_table8634
+ GCC_except_table8639
+ GCC_except_table8679
+ GCC_except_table8707
+ GCC_except_table8749
+ GCC_except_table8843
+ GCC_except_table8901
+ GCC_except_table8921
+ GCC_except_table8924
+ GCC_except_table8943
+ GCC_except_table9002
+ GCC_except_table9006
+ GCC_except_table9010
+ GCC_except_table9011
+ GCC_except_table9012
+ GCC_except_table9013
+ GCC_except_table9014
+ GCC_except_table9016
+ GCC_except_table9018
+ GCC_except_table9022
+ GCC_except_table9033
+ GCC_except_table9036
+ GCC_except_table9057
+ GCC_except_table907
+ GCC_except_table9101
+ GCC_except_table9168
+ GCC_except_table9325
+ GCC_except_table9366
+ GCC_except_table9372
+ GCC_except_table9375
+ GCC_except_table9635
+ GCC_except_table9639
+ GCC_except_table9643
+ GCC_except_table9663
+ GCC_except_table9664
+ GCC_except_table9760
+ GCC_except_table9770
+ GCC_except_table9803
+ GCC_except_table9855
+ GCC_except_table9900
+ GCC_except_table9920
+ GCC_except_table9946
+ GCC_except_table9974
+ _CFNotificationCenterAddObserver
+ _CFNotificationCenterGetDarwinNotifyCenter
+ _CFNotificationCenterRemoveObserver
+ _OBJC_CLASS_$_PFAmbientPosterData
+ _OBJC_CLASS_$_PFAppleArchive
+ _OBJC_CLASS_$_PHAmbientPosterBundle
+ _OBJC_CLASS_$_PHAmbientPosterConfiguration
+ _OBJC_CLASS_$_PHAmbientPosterSelection
+ _OBJC_CLASS_$_PHImportAmbientPosterSource
+ _OBJC_CLASS_$_PHPhotoLibraryCloudStatusObserverCoordinator
+ _OBJC_CLASS_$_PHPrefetchedMediaMetadata
+ _OBJC_CLASS_$_PHResourceRequestReplyGuard
+ _OBJC_CLASS_$_PHShareCommentChangeRequest
+ _OBJC_CLASS_$_PLFileBackedThumbnailVirtualResource
+ _OBJC_CLASS_$_PLMediaMetadataVirtualResource
+ _OBJC_IVAR_$_PHAmbientPosterBundle._configuration
+ _OBJC_IVAR_$_PHAmbientPosterBundle._resourceURLs
+ _OBJC_IVAR_$_PHAmbientPosterBundle._url
+ _OBJC_IVAR_$_PHAmbientPosterConfiguration._coldStartAssetLocalIdentifiers
+ _OBJC_IVAR_$_PHAmbientPosterConfiguration._posterSelection
+ _OBJC_IVAR_$_PHAmbientPosterConfiguration._posterType
+ _OBJC_IVAR_$_PHAmbientPosterConfiguration._version
+ _OBJC_IVAR_$_PHAmbientPosterSelection._assetCloudIdentifiers
+ _OBJC_IVAR_$_PHAmbientPosterSelection._assetCollectionCloudIdentifiers
+ _OBJC_IVAR_$_PHAmbientPosterSelection._frequency
+ _OBJC_IVAR_$_PHAmbientPosterSelection._memorySubtitle
+ _OBJC_IVAR_$_PHAmbientPosterSelection._memoryTitle
+ _OBJC_IVAR_$_PHAmbientPosterSelection._memoryType
+ _OBJC_IVAR_$_PHAmbientPosterSelection._mode
+ _OBJC_IVAR_$_PHAmbientPosterSelection._peopleCloudIdentifiers
+ _OBJC_IVAR_$_PHAmbientPosterSelection._sharedAlbumCloudIdentifiers
+ _OBJC_IVAR_$_PHAmbientPosterSelection._smartAlbumSubtypes
+ _OBJC_IVAR_$_PHAmbientPosterSelection._smartAlbums
+ _OBJC_IVAR_$_PHAmbientPosterSelection._socialGroupCloudIdentifiers
+ _OBJC_IVAR_$_PHAssetExportRequestOptions._forceRatingMetadataBaking
+ _OBJC_IVAR_$_PHAssetExportRequestOptions._shouldExportTitle
+ _OBJC_IVAR_$_PHAssetExportRequestOptions._shouldStripRating
+ _OBJC_IVAR_$_PHAssetResource._prefetchedMediaMetadata
+ _OBJC_IVAR_$_PHAssetResourceFetchResult._typeGroups
+ _OBJC_IVAR_$_PHFetchOptions._includePebblePlaceholderAssetsNumber
+ _OBJC_IVAR_$_PHImportAmbientPosterSource._bundle
+ _OBJC_IVAR_$_PHPhotoLibrary._cloudStatusObserverCoordinator
+ _OBJC_IVAR_$_PHPhotoLibraryCloudStatusObserverCoordinator._cloudStatusHandlerQueue
+ _OBJC_IVAR_$_PHPhotoLibraryCloudStatusObserverCoordinator._cplStatusDelegateQueue
+ _OBJC_IVAR_$_PHPhotoLibraryCloudStatusObserverCoordinator._lazyCPLStatus
+ _OBJC_IVAR_$_PHPhotoLibraryCloudStatusObserverCoordinator._observerRegistrar
+ _OBJC_IVAR_$_PHPhotoLibraryCloudStatusObserverCoordinator._pauseLock
+ _OBJC_IVAR_$_PHPhotoLibraryCloudStatusObserverCoordinator._pauseLock_isObservingCloudPauseNotification
+ _OBJC_IVAR_$_PHPhotoLibraryCloudStatusObserverCoordinator._photoLibrary
+ _OBJC_IVAR_$_PHPrefetchedMediaMetadata._data
+ _OBJC_IVAR_$_PHPrefetchedMediaMetadata._type
+ _OBJC_IVAR_$_PHResourceRequestReplyGuard._delivered
+ _OBJC_IVAR_$_PHServerResourceRequestRunner._replyGuard
+ _OBJC_IVAR_$_PHShareComment._lastEditedDate
+ _OBJC_IVAR_$_PHShareCommentChangeRequest._commentText
+ _OBJC_IVAR_$_PHShareCommentChangeRequest._didSetCommentText
+ _OBJC_IVAR_$_PHSharePost._lastEditedDate
+ _OBJC_IVAR_$_PHSocialGroupChangeRequest._verifyBySelectingInPicker
+ _OBJC_METACLASS_$_PHAmbientPosterBundle
+ _OBJC_METACLASS_$_PHAmbientPosterConfiguration
+ _OBJC_METACLASS_$_PHAmbientPosterSelection
+ _OBJC_METACLASS_$_PHImportAmbientPosterSource
+ _OBJC_METACLASS_$_PHPhotoLibraryCloudStatusObserverCoordinator
+ _OBJC_METACLASS_$_PHPrefetchedMediaMetadata
+ _OBJC_METACLASS_$_PHResourceRequestReplyGuard
+ _OBJC_METACLASS_$_PHShareCommentChangeRequest
+ _PAMediaConversionErrorIsProvenanceProcessingError
+ _PFAppleArchiveExtension
+ _PFAssetBundlePathAmbientPosterDataKey
+ _PFAssetBundlePathSegmentationDataKey
+ _PFIsLockScreenCamera
+ _PHAmbientPosterMemoryTypeDescription
+ _PHAmbientPosterModeDescription
+ _PHAmbientPosterShuffleFrequencyDescription
+ _PHAmbientPosterShuffleSmartAlbumsDescription
+ _PHAmbientPosterTypeDescription
+ _PHAssetExportRequestStarRatingMetadataOperationForAssetWithOptions
+ _PHAssetExportRequestTitleMetadataOperationForAssetWithOptions
+ _PHAssetOriginalStarRatingForAsset
+ _PHAssetOriginalTitleForAsset
+ _PHAssetResourceTypeGroupsIncludesTargetGroups
+ _PHSanitizedContextualVideoThumbnailImageData
+ _PLCameraBundleId
+ _PLCloudPhotoLibraryPauseDidChangeNotification
+ _PLIsMediaanalysisd
+ _PLIsValidContextualVideoThumbnailIdentifier
+ _UTTypeAudio
+ __OBJC_$_CLASS_METHODS_PHAmbientPosterBundle
+ __OBJC_$_CLASS_METHODS_PHAmbientPosterConfiguration
+ __OBJC_$_CLASS_METHODS_PHAmbientPosterSelection
+ __OBJC_$_CLASS_METHODS_PHImportAmbientPosterSource
+ __OBJC_$_CLASS_METHODS_PHPhotoLibrary(ImportDeDup|Search|MediaProcessing|PHDebugUtilities|PHAdoptionUtilities|Repair|PhotosFormat|ProjectExtensions|Widgets|MigrationDate|CloudIdentifierReservations|PXCPLStatus|CollectionShare|PHAsset|CloudPhotoLibrary|FeatureAvailability|CloudIdentifiers|ContentProvenance|OsMigration|PHBatchFetchingArray|PersonAvailability|AssetAnalysis|PhotosKnowledgeSPI|DuplicateProcessing)
+ __OBJC_$_CLASS_METHODS_PHShareCommentChangeRequest
+ __OBJC_$_CLASS_PROP_LIST_PHAmbientPosterConfiguration
+ __OBJC_$_CLASS_PROP_LIST_PHAmbientPosterSelection
+ __OBJC_$_CLASS_PROP_LIST_PHShareCommentChangeRequest
+ __OBJC_$_INSTANCE_METHODS_PHAmbientPosterBundle
+ __OBJC_$_INSTANCE_METHODS_PHAmbientPosterConfiguration
+ __OBJC_$_INSTANCE_METHODS_PHAmbientPosterSelection
+ __OBJC_$_INSTANCE_METHODS_PHImportAmbientPosterSource
+ __OBJC_$_INSTANCE_METHODS_PHPhotoLibrary(ImportDeDup|Search|MediaProcessing|PHDebugUtilities|PHAdoptionUtilities|Repair|PhotosFormat|ProjectExtensions|Widgets|MigrationDate|CloudIdentifierReservations|PXCPLStatus|CollectionShare|PHAsset|CloudPhotoLibrary|FeatureAvailability|CloudIdentifiers|ContentProvenance|OsMigration|PHBatchFetchingArray|PersonAvailability|AssetAnalysis|PhotosKnowledgeSPI|DuplicateProcessing)
+ __OBJC_$_INSTANCE_METHODS_PHPhotoLibraryCloudStatusObserverCoordinator
+ __OBJC_$_INSTANCE_METHODS_PHPrefetchedMediaMetadata
+ __OBJC_$_INSTANCE_METHODS_PHResourceRequestReplyGuard
+ __OBJC_$_INSTANCE_METHODS_PHShareCommentChangeRequest
+ __OBJC_$_INSTANCE_VARIABLES_PHAmbientPosterBundle
+ __OBJC_$_INSTANCE_VARIABLES_PHAmbientPosterConfiguration
+ __OBJC_$_INSTANCE_VARIABLES_PHAmbientPosterSelection
+ __OBJC_$_INSTANCE_VARIABLES_PHImportAmbientPosterSource
+ __OBJC_$_INSTANCE_VARIABLES_PHPhotoLibraryCloudStatusObserverCoordinator
+ __OBJC_$_INSTANCE_VARIABLES_PHPrefetchedMediaMetadata
+ __OBJC_$_INSTANCE_VARIABLES_PHResourceRequestReplyGuard
+ __OBJC_$_INSTANCE_VARIABLES_PHShareCommentChangeRequest
+ __OBJC_$_PROP_LIST_PHAmbientPosterBundle
+ __OBJC_$_PROP_LIST_PHAmbientPosterConfiguration
+ __OBJC_$_PROP_LIST_PHAmbientPosterSelection
+ __OBJC_$_PROP_LIST_PHPhotoLibraryCloudStatusObserverCoordinator
+ __OBJC_$_PROP_LIST_PHPrefetchedMediaMetadata
+ __OBJC_$_PROP_LIST_PHResourceRequestReplyGuard
+ __OBJC_$_PROP_LIST_PHShareCommentChangeRequest
+ __OBJC_CLASS_PROTOCOLS_$_PHAmbientPosterConfiguration
+ __OBJC_CLASS_PROTOCOLS_$_PHAmbientPosterSelection
+ __OBJC_CLASS_PROTOCOLS_$_PHPhotoLibrary(ImportDeDup|Search|MediaProcessing|PHDebugUtilities|PHAdoptionUtilities|Repair|PhotosFormat|ProjectExtensions|Widgets|MigrationDate|CloudIdentifierReservations|PXCPLStatus|CollectionShare|PHAsset|CloudPhotoLibrary|FeatureAvailability|CloudIdentifiers|ContentProvenance|OsMigration|PHBatchFetchingArray|PersonAvailability|AssetAnalysis|PhotosKnowledgeSPI|DuplicateProcessing)
+ __OBJC_CLASS_PROTOCOLS_$_PHPhotoLibraryCloudStatusObserverCoordinator
+ __OBJC_CLASS_PROTOCOLS_$_PHShareCommentChangeRequest
+ __OBJC_CLASS_RO_$_PHAmbientPosterBundle
+ __OBJC_CLASS_RO_$_PHAmbientPosterConfiguration
+ __OBJC_CLASS_RO_$_PHAmbientPosterSelection
+ __OBJC_CLASS_RO_$_PHImportAmbientPosterSource
+ __OBJC_CLASS_RO_$_PHPhotoLibraryCloudStatusObserverCoordinator
+ __OBJC_CLASS_RO_$_PHPrefetchedMediaMetadata
+ __OBJC_CLASS_RO_$_PHResourceRequestReplyGuard
+ __OBJC_CLASS_RO_$_PHShareCommentChangeRequest
+ __OBJC_METACLASS_RO_$_PHAmbientPosterBundle
+ __OBJC_METACLASS_RO_$_PHAmbientPosterConfiguration
+ __OBJC_METACLASS_RO_$_PHAmbientPosterSelection
+ __OBJC_METACLASS_RO_$_PHImportAmbientPosterSource
+ __OBJC_METACLASS_RO_$_PHPhotoLibraryCloudStatusObserverCoordinator
+ __OBJC_METACLASS_RO_$_PHPrefetchedMediaMetadata
+ __OBJC_METACLASS_RO_$_PHResourceRequestReplyGuard
+ __OBJC_METACLASS_RO_$_PHShareCommentChangeRequest
+ __PLSafeEntityForNameInManagedObjectContext
+ ___100-[PHAmbientPosterBundle writeToDestinationFolderURL:photoLibrary:compress:assetBundleHandler:error:]_block_invoke
+ ___102-[PHAssetCreationRequestPlaceholderSupport _retrieveSharedStreamResourcesForSourceAsset:photoLibrary:]_block_invoke
+ ___103-[PHAssetCreationRequestPlaceholderSupport _directUploadShareAssetAfterResourceDownloadInPhotoLibrary:]_block_invoke
+ ___103-[PHAssetCreationRequestPlaceholderSupport _directUploadShareAssetAfterResourceDownloadInPhotoLibrary:]_block_invoke_2
+ ___113-[PHAssetCreationRequestPlaceholderSupport _updateManagedAssetAfterResourceDownload:preservePlaceholderForRetry:]_block_invoke
+ ___142-[PHCloudSharedAssetExportRequest _requestFileURLsForAsset:withOptions:networkAccessAllowed:progressHandler:resultHandler:resultHandlerQueue:]_block_invoke
+ ___23-[PHImportAsset rating]_block_invoke
+ ___35+[PHPhotoLibrary angelPhotoLibrary]_block_invoke
+ ___37-[PHAmbientPosterBundle resourceURLs]_block_invoke
+ ___45+[PHPhotoLibrary setAngelPhotoLibrary:error:]_block_invoke
+ ___53-[PHPhotoLibraryCloudStatusObserverCoordinator reset]_block_invoke
+ ___53-[PHPhotoLibraryCloudStatusObserverCoordinator reset]_block_invoke_2
+ ___56-[PHPhotoLibrary(OsMigration) _assetBytesForOsMigration]_block_invoke
+ ___58-[PHPhotoLibraryCloudStatusObserverCoordinator invalidate]_block_invoke
+ ___63-[PHAmbientPosterBundle ingestResourcesIntoPhotoLibrary:error:]_block_invoke
+ ___63-[PHAmbientPosterBundle ingestResourcesIntoPhotoLibrary:error:]_block_invoke_2
+ ___65-[PHPhotoLibraryCloudStatusObserverCoordinator registerObserver:]_block_invoke
+ ___66+[PHAssetResource(Private) _masterThumbnailAssetResourceForAsset:]_block_invoke
+ ___69-[PHPhotoLibraryCloudStatusObserverCoordinator initWithPhotoLibrary:]_block_invoke
+ ___69-[PHPhotoLibraryCloudStatusObserverCoordinator initWithPhotoLibrary:]_block_invoke_2
+ ___69-[PHServerResourceRequestRunner _newProgressWithReplyOnCancellation:]_block_invoke
+ ___74-[PHPhotoLibraryCloudStatusObserverCoordinator _processCPLStatusDidChange]_block_invoke
+ ___74-[PHPhotoLibraryCloudStatusObserverCoordinator _publishCloudStatusUpdate:]_block_invoke
+ ___77+[PHSearch ocrTextLinesForAssetUUID:inPhotoLibrary:includeLowConfidenceText:]_block_invoke
+ ___77+[PHSearch ocrTextLinesForAssetUUID:inPhotoLibrary:includeLowConfidenceText:]_block_invoke_2
+ ___78+[PHCloudFeedEntry fetchEntriesInCollectionShare:filter:earliestDate:options:]_block_invoke
+ ___84-[PHPhotoLibraryCloudStatusObserverCoordinator _stopObservingCloudPauseNotification]_block_invoke
+ ___84-[PHPhotoLibraryCloudStatusObserverCoordinator getCloudStatusWithCompletionHandler:]_block_invoke
+ ___84-[PHPhotoLibraryCloudStatusObserverCoordinator getCloudStatusWithCompletionHandler:]_block_invoke_2
+ ___84-[PHPhotoLibraryCloudStatusObserverCoordinator getCloudStatusWithCompletionHandler:]_block_invoke_3
+ ___84-[PHPhotoLibraryCloudStatusObserverCoordinator getCloudStatusWithCompletionHandler:]_block_invoke_4
+ ___84-[PHPhotoLibraryCloudStatusObserverCoordinator getCloudStatusWithCompletionHandler:]_block_invoke_5
+ ___86-[PHCollectionShare _updateAccessRequestForParticipant:toAcceptanceStatus:completion:]_block_invoke
+ ___88-[PHPhotoLibrary(OsMigration) _thumbnailOnlyAssetBytesForOsMigrationWithGroupedResults:]_block_invoke
+ ___89-[PHAmbientPosterConfiguration saveForPhotoLibrary:compress:coldStartAssetHandler:error:]_block_invoke
+ ___96-[PHPhotoLibraryCloudStatusObserverCoordinator _startObservingCloudPauseNotificationIfNecessary]_block_invoke
+ ___PHSanitizedContextualVideoThumbnailImageData_block_invoke
+ ___block_descriptor_40_e8_32bs_e35_v24?0"PHAsset"8"PFAssetBundle"16ls32l8
+ ___block_descriptor_40_e8_32r_e27_B24?0"NSURL"8"NSError"16lr32l8
+ ___block_descriptor_40_e8_32s_e15_v32?0816^B24ls32l8
+ ___block_descriptor_40_e8_32w_e39_v24?0"PLCPLClientStatus"8"NSError"16lw32l8
+ ___block_descriptor_48_e8_32s40bs_e39_v24?0"PLCPLClientStatus"8"NSError"16ls32l8s40l8
+ ___block_descriptor_56_e8_32s40s48s_e20_v20?0i8"NSError"12ls32l8s40l8s48l8
+ ___block_descriptor_64_e8_32s40s48r_e5_v8?0ls32l8s40l8r48l8
+ ___block_descriptor_64_e8_32s40s48s56r_e17_v16?0"NSError"8ls32l8r56l8s40l8s48l8
+ ___block_descriptor_72_e8_32s40s48bs56r64r_e34_v24?0"UIImage"8"NSDictionary"16ls48l8s32l8s40l8r56l8r64l8
+ ___block_descriptor_80_e8_32s40s48s56bs64r_e25_v16?0"PHImportResults"8ls32l8s40l8s48l8r64l8s56l8
+ ___block_descriptor_80_e8_32s40s48s56bs64r_e29_v24?0"NSArray"8"NSArray"16ls32l8s40l8s48l8r64l8s56l8
+ ___block_descriptor_81_e8_32s40s48r56r64r72r_e5_v8?0lr48l8s32l8s40l8r56l8r64l8r72l8
+ ___block_descriptor_96_e8_32s40s48s56s64s72s80r88r_e24_v16?0"PLPhotoLibrary"8ls32l8r80l8s40l8r88l8s48l8s56l8s64l8s72l8
+ ___swift_instantiateConcreteTypeFromMangledNameAbstractV2
+ __cloudPauseDidChange
+ __fetchTypeForAssetCollectionLocalIdentifierCode.pl_once_object_36
+ __fetchTypeForAssetCollectionLocalIdentifierCode.pl_once_token_36
+ __simpleDeleteValidatorsWithManagedObjectContext:.pl_once_object_16
+ __simpleDeleteValidatorsWithManagedObjectContext:.pl_once_token_16
+ _additionalPropertiesToFetchOnPrimaryObject.pl_once_object_55
+ _additionalPropertiesToFetchOnPrimaryObject.pl_once_object_68
+ _additionalPropertiesToFetchOnPrimaryObject.pl_once_token_55
+ _additionalPropertiesToFetchOnPrimaryObject.pl_once_token_68
+ _allowedEntities.pl_once_object_81
+ _allowedEntities.pl_once_object_82
+ _allowedEntities.pl_once_token_81
+ _allowedEntities.pl_once_token_82
+ _analyticsPropertiesToFetch.pl_once_object_15
+ _analyticsPropertiesToFetch.pl_once_token_15
+ _angelPhotoLibrary
+ _angelPhotoLibraryLock
+ _associated conformance So26PHAssetResourceFetchResultCSl6Photos11SubSequenceSl_Sl
+ _associated conformance So26PHAssetResourceFetchResultCSl6Photos5IndexSl_SL
+ _associated conformance So26PHAssetResourceFetchResultCSl6Photos7IndicesSl_Sl
+ _associated conformance So26PHAssetResourceFetchResultCSl6PhotosST
+ _corePropertiesToFetch.pl_once_object_15
+ _corePropertiesToFetch.pl_once_token_15
+ _dateRangeTitleGenerator.pl_once_object_17
+ _dateRangeTitleGenerator.pl_once_token_17
+ _entityKeyMap.pl_once_object_15
+ _entityKeyMap.pl_once_object_16
+ _entityKeyMap.pl_once_token_15
+ _entityKeyMap.pl_once_token_16
+ _handleUnsupportedAssetCollectionFetchTypeForLocalIdentifier.pl_once_object_49
+ _handleUnsupportedAssetCollectionFetchTypeForLocalIdentifier.pl_once_token_49
+ _kPLImageWriterBatchImageDictionaries
+ _kPLImageWriterJobCompletionBlock
+ _kPLImageWriterJobTypeBatchImage
+ _kPLImageWriterPhotoDestinationPath
+ _kPLImageWriterPhotoIrisAssetUUID
+ _kPLImageWriterPreviewImageRef
+ _kPLImageWriterReplayedCameraJob
+ _kPLImageWriterVideoDestinationPath
+ _propertiesToFetch.pl_once_object_19
+ _propertiesToFetch.pl_once_object_23
+ _propertiesToFetch.pl_once_object_28
+ _propertiesToFetch.pl_once_object_50
+ _propertiesToFetch.pl_once_object_54
+ _propertiesToFetch.pl_once_object_67
+ _propertiesToFetch.pl_once_object_74
+ _propertiesToFetch.pl_once_token_19
+ _propertiesToFetch.pl_once_token_23
+ _propertiesToFetch.pl_once_token_28
+ _propertiesToFetch.pl_once_token_50
+ _propertiesToFetch.pl_once_token_54
+ _propertiesToFetch.pl_once_token_67
+ _propertiesToFetch.pl_once_token_74
+ _propertiesToFetchWithHint:.pl_once_object_15
+ _propertiesToFetchWithHint:.pl_once_token_15
+ _publicPHObjectChangeClasses.pl_once_object_29
+ _publicPHObjectChangeClasses.pl_once_token_29
+ _sharedLazyPhotoLibraryForCMM.pl_once_object_55
+ _sharedLazyPhotoLibraryForCMM.pl_once_token_55
+ _swift_getTypeByMangledNameInContextInMetadataState2
+ _symbolic $sSl
+ _symbolic SIySo26PHAssetResourceFetchResultCG
+ _symbolic _____ySo26PHAssetResourceFetchResultCG s5SliceV
+ _uniqueObjectIDCache.pl_once_object_80
+ _uniqueObjectIDCache.pl_once_token_80
- +[PHAssetCreationRequest _originalResourceTypeFromAdjustedResourceType:sourceAssetIsLoopingVideo:sourceAssetIsVideo:]
- +[PHAssetExportRequest _adjustedProvenanceRenderURLToShareForAsset:options:fileURLs:]
- +[PHAssetExportRequest _shouldCombineEditedProvenanceIntoRenderForAsset:options:fileURLs:]
- +[PHAssetResource resources:matchingTypeGroup:]
- +[PHAssetResourceFetchResult fetchResultWithAssets:resourceTypeGroup:]
- +[PHCloudFeedEntry fetchEntriesInCollectionShare:filter:options:]
- +[PHImportAsset scanAssetsForProvenanceData:atEnd:]
- +[PHPhotoLibrary imagePickerPhotoLibrary]
- +[PHPhotoLibrary setImagePickerPhotoLibrary:error:]
- +[PHQuery queryForEntriesInCollectionShare:filter:options:]
- +[PHResourceLocalAvailabilityRequest _shouldAddOriginalProvenanceResourceToResourcesToShareForAsset:shouldStripProvenance:]
- -[PHAssetCreationRequestPlaceholderSupport _updateManagedAssetAfterResourceDownload:]
- -[PHAssetResourceFetchResult initWithAssets:resourceTypeGroup:]
- -[PHAssetResourceFetchResult typeGroup]
- -[PHFindQueryContext fetchedLexemeIDs]
- -[PHImportAsset hasProvenanceMetadata]
- -[PHPhotoLibrary _addCloudStatusObservers:authorizationStatus:]
- -[PHPhotoLibrary _assetBytesForOsMigration]
- -[PHPhotoLibrary _cachedCloudStatus]
- -[PHPhotoLibrary _initializeCPLStatus]
- -[PHPhotoLibrary _processCPLStatusDidChange]
- -[PHPhotoLibrary _publishCloudStatusUpdate:]
- -[PHPhotoLibrary _removeCloudStatusObserver:]
- -[PHPhotoLibrary _setCachedCloudStatus:]
- -[PHPhotoLibrary _setupLazyCPLStatusIfNecessary]
- -[PHPhotoLibrary estimatedLibrarySizeForOsMigration]
- -[PHPhotoLibrary statusDidChange:]
- -[PHServerResourceRequestRunner _safeReply:]
- -[PHShareParticipantChangeRequest approveAccessRequest]
- -[PHShareParticipantChangeRequest blockAccessRequest]
- -[PHShareParticipantChangeRequest denyAccessRequest]
- -[PHShareParticipantChangeRequest unblockAccessRequest]
- -[PHSharePost lastModifiedDate]
- GCC_except_table10027
- GCC_except_table10118
- GCC_except_table10240
- GCC_except_table10250
- GCC_except_table10264
- GCC_except_table10265
- GCC_except_table10272
- GCC_except_table10275
- GCC_except_table10298
- GCC_except_table10299
- GCC_except_table10300
- GCC_except_table10301
- GCC_except_table10302
- GCC_except_table10303
- GCC_except_table10304
- GCC_except_table10305
- GCC_except_table10308
- GCC_except_table10309
- GCC_except_table10310
- GCC_except_table10311
- GCC_except_table10312
- GCC_except_table10314
- GCC_except_table10315
- GCC_except_table10317
- GCC_except_table10318
- GCC_except_table10319
- GCC_except_table10320
- GCC_except_table10321
- GCC_except_table10322
- GCC_except_table10324
- GCC_except_table10325
- GCC_except_table10326
- GCC_except_table10327
- GCC_except_table10328
- GCC_except_table10329
- GCC_except_table10330
- GCC_except_table10332
- GCC_except_table10333
- GCC_except_table10334
- GCC_except_table10335
- GCC_except_table10336
- GCC_except_table10339
- GCC_except_table10340
- GCC_except_table10342
- GCC_except_table10343
- GCC_except_table10344
- GCC_except_table10346
- GCC_except_table10347
- GCC_except_table10349
- GCC_except_table10350
- GCC_except_table10351
- GCC_except_table10352
- GCC_except_table10353
- GCC_except_table10354
- GCC_except_table10355
- GCC_except_table10356
- GCC_except_table10357
- GCC_except_table10358
- GCC_except_table10359
- GCC_except_table10360
- GCC_except_table10361
- GCC_except_table10362
- GCC_except_table10363
- GCC_except_table10364
- GCC_except_table10365
- GCC_except_table10366
- GCC_except_table10367
- GCC_except_table10368
- GCC_except_table10369
- GCC_except_table10370
- GCC_except_table10379
- GCC_except_table10380
- GCC_except_table10389
- GCC_except_table10404
- GCC_except_table10414
- GCC_except_table1044
- GCC_except_table10527
- GCC_except_table10536
- GCC_except_table10537
- GCC_except_table10538
- GCC_except_table10539
- GCC_except_table10540
- GCC_except_table10541
- GCC_except_table10542
- GCC_except_table10553
- GCC_except_table10571
- GCC_except_table10604
- GCC_except_table10605
- GCC_except_table10606
- GCC_except_table10607
- GCC_except_table10608
- GCC_except_table10618
- GCC_except_table10636
- GCC_except_table10637
- GCC_except_table10638
- GCC_except_table10639
- GCC_except_table10640
- GCC_except_table10641
- GCC_except_table10642
- GCC_except_table10643
- GCC_except_table10645
- GCC_except_table10682
- GCC_except_table10683
- GCC_except_table10687
- GCC_except_table10706
- GCC_except_table1071
- GCC_except_table1075
- GCC_except_table10793
- GCC_except_table1084
- GCC_except_table1086
- GCC_except_table10886
- GCC_except_table11054
- GCC_except_table11073
- GCC_except_table11076
- GCC_except_table11077
- GCC_except_table11103
- GCC_except_table11105
- GCC_except_table11195
- GCC_except_table11223
- GCC_except_table11757
- GCC_except_table11914
- GCC_except_table11917
- GCC_except_table11923
- GCC_except_table11931
- GCC_except_table11935
- GCC_except_table11937
- GCC_except_table11941
- GCC_except_table11947
- GCC_except_table12053
- GCC_except_table12073
- GCC_except_table12075
- GCC_except_table12077
- GCC_except_table12079
- GCC_except_table12114
- GCC_except_table12163
- GCC_except_table12170
- GCC_except_table12172
- GCC_except_table12174
- GCC_except_table12180
- GCC_except_table1220
- GCC_except_table12217
- GCC_except_table12348
- GCC_except_table1236
- GCC_except_table12374
- GCC_except_table12386
- GCC_except_table12428
- GCC_except_table12430
- GCC_except_table12443
- GCC_except_table12548
- GCC_except_table12552
- GCC_except_table12593
- GCC_except_table12597
- GCC_except_table12606
- GCC_except_table12607
- GCC_except_table12614
- GCC_except_table1263
- GCC_except_table12652
- GCC_except_table12659
- GCC_except_table12671
- GCC_except_table12676
- GCC_except_table12726
- GCC_except_table12818
- GCC_except_table12821
- GCC_except_table12829
- GCC_except_table12869
- GCC_except_table12888
- GCC_except_table12899
- GCC_except_table12961
- GCC_except_table12964
- GCC_except_table12972
- GCC_except_table12978
- GCC_except_table12980
- GCC_except_table13045
- GCC_except_table13123
- GCC_except_table13127
- GCC_except_table13131
- GCC_except_table13168
- GCC_except_table13192
- GCC_except_table13199
- GCC_except_table13338
- GCC_except_table13350
- GCC_except_table13444
- GCC_except_table13511
- GCC_except_table1355
- GCC_except_table13717
- GCC_except_table13796
- GCC_except_table13838
- GCC_except_table13887
- GCC_except_table13897
- GCC_except_table13917
- GCC_except_table13932
- GCC_except_table13960
- GCC_except_table13962
- GCC_except_table13975
- GCC_except_table13977
- GCC_except_table13979
- GCC_except_table13998
- GCC_except_table14144
- GCC_except_table14155
- GCC_except_table14182
- GCC_except_table14188
- GCC_except_table14204
- GCC_except_table14274
- GCC_except_table14276
- GCC_except_table14322
- GCC_except_table14324
- GCC_except_table14348
- GCC_except_table14351
- GCC_except_table14505
- GCC_except_table1461
- GCC_except_table1553
- GCC_except_table1578
- GCC_except_table1624
- GCC_except_table1699
- GCC_except_table1797
- GCC_except_table1898
- GCC_except_table1902
- GCC_except_table1922
- GCC_except_table1927
- GCC_except_table1931
- GCC_except_table1941
- GCC_except_table2130
- GCC_except_table2134
- GCC_except_table2136
- GCC_except_table2138
- GCC_except_table2140
- GCC_except_table2142
- GCC_except_table2144
- GCC_except_table2154
- GCC_except_table2156
- GCC_except_table2158
- GCC_except_table2170
- GCC_except_table2202
- GCC_except_table2204
- GCC_except_table2206
- GCC_except_table2208
- GCC_except_table2210
- GCC_except_table2212
- GCC_except_table2214
- GCC_except_table2216
- GCC_except_table2218
- GCC_except_table2220
- GCC_except_table2222
- GCC_except_table2224
- GCC_except_table2226
- GCC_except_table2228
- GCC_except_table2230
- GCC_except_table2232
- GCC_except_table2246
- GCC_except_table2248
- GCC_except_table2253
- GCC_except_table2255
- GCC_except_table2284
- GCC_except_table2286
- GCC_except_table2289
- GCC_except_table2292
- GCC_except_table2332
- GCC_except_table2400
- GCC_except_table2405
- GCC_except_table2416
- GCC_except_table2428
- GCC_except_table2466
- GCC_except_table2637
- GCC_except_table2650
- GCC_except_table2678
- GCC_except_table2693
- GCC_except_table2712
- GCC_except_table2722
- GCC_except_table2759
- GCC_except_table2764
- GCC_except_table2826
- GCC_except_table2929
- GCC_except_table2940
- GCC_except_table2942
- GCC_except_table2948
- GCC_except_table2956
- GCC_except_table2988
- GCC_except_table3064
- GCC_except_table3069
- GCC_except_table3074
- GCC_except_table3077
- GCC_except_table3087
- GCC_except_table3098
- GCC_except_table3100
- GCC_except_table3107
- GCC_except_table3234
- GCC_except_table3238
- GCC_except_table3241
- GCC_except_table3308
- GCC_except_table3316
- GCC_except_table3351
- GCC_except_table3355
- GCC_except_table3360
- GCC_except_table3490
- GCC_except_table3527
- GCC_except_table3533
- GCC_except_table3536
- GCC_except_table3546
- GCC_except_table3550
- GCC_except_table3556
- GCC_except_table3559
- GCC_except_table3564
- GCC_except_table3579
- GCC_except_table3584
- GCC_except_table3595
- GCC_except_table3596
- GCC_except_table3613
- GCC_except_table3622
- GCC_except_table3719
- GCC_except_table3725
- GCC_except_table3746
- GCC_except_table3748
- GCC_except_table3750
- GCC_except_table3797
- GCC_except_table3825
- GCC_except_table3856
- GCC_except_table3858
- GCC_except_table3876
- GCC_except_table3881
- GCC_except_table4044
- GCC_except_table4078
- GCC_except_table4086
- GCC_except_table4088
- GCC_except_table4103
- GCC_except_table4106
- GCC_except_table4141
- GCC_except_table4146
- GCC_except_table4147
- GCC_except_table4414
- GCC_except_table4421
- GCC_except_table4451
- GCC_except_table4475
- GCC_except_table4477
- GCC_except_table4482
- GCC_except_table4487
- GCC_except_table4502
- GCC_except_table4523
- GCC_except_table4536
- GCC_except_table4537
- GCC_except_table4597
- GCC_except_table4922
- GCC_except_table4932
- GCC_except_table4991
- GCC_except_table4993
- GCC_except_table4997
- GCC_except_table4999
- GCC_except_table5002
- GCC_except_table5072
- GCC_except_table5077
- GCC_except_table5107
- GCC_except_table5237
- GCC_except_table5241
- GCC_except_table5589
- GCC_except_table5620
- GCC_except_table5666
- GCC_except_table5685
- GCC_except_table5691
- GCC_except_table5697
- GCC_except_table5709
- GCC_except_table5711
- GCC_except_table5742
- GCC_except_table5745
- GCC_except_table5747
- GCC_except_table5754
- GCC_except_table5763
- GCC_except_table5767
- GCC_except_table5776
- GCC_except_table5780
- GCC_except_table5819
- GCC_except_table5852
- GCC_except_table5857
- GCC_except_table5881
- GCC_except_table5885
- GCC_except_table5889
- GCC_except_table5911
- GCC_except_table5917
- GCC_except_table5921
- GCC_except_table5935
- GCC_except_table5938
- GCC_except_table5941
- GCC_except_table5964
- GCC_except_table5998
- GCC_except_table6019
- GCC_except_table6028
- GCC_except_table6067
- GCC_except_table6079
- GCC_except_table6113
- GCC_except_table6116
- GCC_except_table6122
- GCC_except_table6126
- GCC_except_table6171
- GCC_except_table6200
- GCC_except_table6227
- GCC_except_table6229
- GCC_except_table6243
- GCC_except_table6312
- GCC_except_table6390
- GCC_except_table6395
- GCC_except_table6400
- GCC_except_table6558
- GCC_except_table6561
- GCC_except_table6574
- GCC_except_table6599
- GCC_except_table6609
- GCC_except_table6612
- GCC_except_table6651
- GCC_except_table6688
- GCC_except_table6690
- GCC_except_table7090
- GCC_except_table7110
- GCC_except_table7123
- GCC_except_table7136
- GCC_except_table7155
- GCC_except_table7186
- GCC_except_table7189
- GCC_except_table7191
- GCC_except_table7193
- GCC_except_table7195
- GCC_except_table7204
- GCC_except_table7252
- GCC_except_table7266
- GCC_except_table7304
- GCC_except_table7306
- GCC_except_table7345
- GCC_except_table7598
- GCC_except_table7601
- GCC_except_table7623
- GCC_except_table7630
- GCC_except_table7646
- GCC_except_table7648
- GCC_except_table7649
- GCC_except_table7650
- GCC_except_table7651
- GCC_except_table7652
- GCC_except_table7653
- GCC_except_table7664
- GCC_except_table7665
- GCC_except_table7823
- GCC_except_table802
- GCC_except_table8042
- GCC_except_table805
- GCC_except_table806
- GCC_except_table807
- GCC_except_table808
- GCC_except_table8087
- GCC_except_table809
- GCC_except_table8105
- GCC_except_table8106
- GCC_except_table8166
- GCC_except_table8188
- GCC_except_table8192
- GCC_except_table8199
- GCC_except_table8253
- GCC_except_table8453
- GCC_except_table8455
- GCC_except_table8502
- GCC_except_table8542
- GCC_except_table8546
- GCC_except_table8548
- GCC_except_table8550
- GCC_except_table8562
- GCC_except_table8567
- GCC_except_table8607
- GCC_except_table8635
- GCC_except_table8677
- GCC_except_table8769
- GCC_except_table8827
- GCC_except_table8847
- GCC_except_table8850
- GCC_except_table8869
- GCC_except_table889
- GCC_except_table8928
- GCC_except_table8932
- GCC_except_table8936
- GCC_except_table8937
- GCC_except_table8938
- GCC_except_table8939
- GCC_except_table8940
- GCC_except_table8942
- GCC_except_table8944
- GCC_except_table8948
- GCC_except_table8959
- GCC_except_table8962
- GCC_except_table8983
- GCC_except_table9027
- GCC_except_table9092
- GCC_except_table9249
- GCC_except_table9290
- GCC_except_table9296
- GCC_except_table9299
- GCC_except_table9562
- GCC_except_table9566
- GCC_except_table9570
- GCC_except_table9590
- GCC_except_table9591
- GCC_except_table9687
- GCC_except_table9697
- GCC_except_table9730
- GCC_except_table9782
- GCC_except_table9827
- GCC_except_table9847
- GCC_except_table9873
- GCC_except_table9901
- GCC_except_table9934
- GCC_except_table9936
- GCC_except_table994
- _NSFilePosixPermissions
- _OBJC_IVAR_$_PHAssetResourceFetchResult._typeGroup
- _OBJC_IVAR_$_PHPhotoLibrary._cachedCloudStatus
- _OBJC_IVAR_$_PHPhotoLibrary._cloudStatusHandlerQueue
- _OBJC_IVAR_$_PHPhotoLibrary._cloudStatusObserverRegistrar
- _OBJC_IVAR_$_PHPhotoLibrary._cplStatusDelegateQueue
- _OBJC_IVAR_$_PHPhotoLibrary._lazyCPLStatus
- _OBJC_IVAR_$_PHSharePost._lastModifiedDate
- _PHIsImageAssetResourceType
- _PHIsVideoAssetResourceType
- _PLGatekeeperXPCGetLog
- _PLIsCamera
- _PLIsSharedCollectionsFeatureEnabled
- _PLSafeEntityForNameInManagedObjectContext
- __OBJC_$_CLASS_METHODS_PHPhotoLibrary(ImportDeDup|Search|MediaProcessing|PHDebugUtilities|PHAdoptionUtilities|Repair|PhotosFormat|ProjectExtensions|Widgets|MigrationDate|CloudIdentifierReservations|PXCPLStatus|CollectionShare|PHAsset|CloudPhotoLibrary|FeatureAvailability|CloudIdentifiers|ContentProvenance|PHBatchFetchingArray|PersonAvailability|AssetAnalysis|PhotosKnowledgeSPI|DuplicateProcessing)
- __OBJC_$_INSTANCE_METHODS_PHPhotoLibrary(ImportDeDup|Search|MediaProcessing|PHDebugUtilities|PHAdoptionUtilities|Repair|PhotosFormat|ProjectExtensions|Widgets|MigrationDate|CloudIdentifierReservations|PXCPLStatus|CollectionShare|PHAsset|CloudPhotoLibrary|FeatureAvailability|CloudIdentifiers|ContentProvenance|PHBatchFetchingArray|PersonAvailability|AssetAnalysis|PhotosKnowledgeSPI|DuplicateProcessing)
- __OBJC_CLASS_PROTOCOLS_$_PHPhotoLibrary(ImportDeDup|Search|MediaProcessing|PHDebugUtilities|PHAdoptionUtilities|Repair|PhotosFormat|ProjectExtensions|Widgets|MigrationDate|CloudIdentifierReservations|PXCPLStatus|CollectionShare|PHAsset|CloudPhotoLibrary|FeatureAvailability|CloudIdentifiers|ContentProvenance|PHBatchFetchingArray|PersonAvailability|AssetAnalysis|PhotosKnowledgeSPI|DuplicateProcessing)
- ___151-[PHAssetExportRequest _processResourcesAtFileURLs:forAsset:withOptions:progress:processingUnitCount:replacementLivePhotoPairingIdentifier:completion:]_block_invoke_4
- ___151-[PHAssetExportRequest _processResourcesAtFileURLs:forAsset:withOptions:progress:processingUnitCount:replacementLivePhotoPairingIdentifier:completion:]_block_invoke_5
- ___151-[PHAssetExportRequest _processResourcesAtFileURLs:forAsset:withOptions:progress:processingUnitCount:replacementLivePhotoPairingIdentifier:completion:]_block_invoke_6
- ___151-[PHAssetExportRequest _processResourcesAtFileURLs:forAsset:withOptions:progress:processingUnitCount:replacementLivePhotoPairingIdentifier:completion:]_block_invoke_7
- ___151-[PHAssetExportRequest _processResourcesAtFileURLs:forAsset:withOptions:progress:processingUnitCount:replacementLivePhotoPairingIdentifier:completion:]_block_invoke_8
- ___151-[PHAssetExportRequest _processResourcesAtFileURLs:forAsset:withOptions:progress:processingUnitCount:replacementLivePhotoPairingIdentifier:completion:]_block_invoke_9
- ___36-[PHPhotoLibrary _resetCachedValues]_block_invoke
- ___36-[PHPhotoLibrary _resetCachedValues]_block_invoke_2
- ___36-[PHPhotoLibrary _resetCachedValues]_block_invoke_3
- ___41+[PHPhotoLibrary imagePickerPhotoLibrary]_block_invoke
- ___43-[PHPhotoLibrary _assetBytesForOsMigration]_block_invoke
- ___44-[PHPhotoLibrary _processCPLStatusDidChange]_block_invoke
- ___44-[PHPhotoLibrary _publishCloudStatusUpdate:]_block_invoke
- ___46-[PHPhotoLibrary registerCloudStatusObserver:]_block_invoke
- ___50-[PHPhotoLibrary _invalidateEverythingWithReason:]_block_invoke_2
- ___51+[PHImportAsset scanAssetsForProvenanceData:atEnd:]_block_invoke
- ___51+[PHImportAsset scanAssetsForProvenanceData:atEnd:]_block_invoke_2
- ___51+[PHPhotoLibrary setImagePickerPhotoLibrary:error:]_block_invoke
- ___52+[PHSearch ocrTextLinesForAssetUUID:inPhotoLibrary:]_block_invoke
- ___52+[PHSearch ocrTextLinesForAssetUUID:inPhotoLibrary:]_block_invoke_2
- ___54-[PHPhotoLibrary getCloudStatusWithCompletionHandler:]_block_invoke
- ___54-[PHPhotoLibrary getCloudStatusWithCompletionHandler:]_block_invoke_2
- ___56+[PHAsset fetchAssetObjectIdsForOsMigrationWithOptions:]_block_invoke_2
- ___65+[PHCloudFeedEntry fetchEntriesInCollectionShare:filter:options:]_block_invoke
- ___85-[PHAssetCreationRequestPlaceholderSupport _updateManagedAssetAfterResourceDownload:]_block_invoke
- ___85-[PHServerResourceRequestRunner chooseVideoWithRequest:library:clientBundleID:reply:]_block_invoke_3
- ___block_descriptor_104_e8_32s40s48s56s64s72s80s88r96r_e5_v8?0ls32l8s40l8r88l8s48l8r96l8s56l8s64l8s72l8s80l8
- ___block_descriptor_48_e8_32bs40w_e39_v24?0"PLCPLClientStatus"8"NSError"16ls32l8w40l8
- ___block_descriptor_48_e8_32s40s_e20_v20?0i8"NSError"12ls32l8s40l8
- ___block_descriptor_48_e8_32s40w_e39_v24?0"PLCPLClientStatus"8"NSError"16lw40l8s32l8
- ___block_descriptor_64_e8_32s40s48r_e5_v8?0lr48l8s32l8s40l8
- ___block_descriptor_65_e8_32s40r48r_e5_v8?0lr40l8s32l8r48l8
- __fetchTypeForAssetCollectionLocalIdentifierCode.pl_once_object_25
- __fetchTypeForAssetCollectionLocalIdentifierCode.pl_once_token_25
- __simpleDeleteValidatorsWithManagedObjectContext:.pl_once_object_5
- __simpleDeleteValidatorsWithManagedObjectContext:.pl_once_token_5
- _additionalPropertiesToFetchOnPrimaryObject.pl_once_object_54
- _additionalPropertiesToFetchOnPrimaryObject.pl_once_object_67
- _additionalPropertiesToFetchOnPrimaryObject.pl_once_token_54
- _additionalPropertiesToFetchOnPrimaryObject.pl_once_token_67
- _allowedEntities.pl_once_object_74
- _allowedEntities.pl_once_object_75
- _allowedEntities.pl_once_token_74
- _allowedEntities.pl_once_token_75
- _analyticsPropertiesToFetch.pl_once_object_4
- _analyticsPropertiesToFetch.pl_once_token_4
- _associated conformance So26PHAssetResourceFetchResultC6PhotosE5IndexVSLACSQ
- _corePropertiesToFetch.pl_once_object_4
- _corePropertiesToFetch.pl_once_token_4
- _dateRangeTitleGenerator.pl_once_object_6
- _dateRangeTitleGenerator.pl_once_token_6
- _entityKeyMap.pl_once_object_4
- _entityKeyMap.pl_once_object_5
- _entityKeyMap.pl_once_token_4
- _entityKeyMap.pl_once_token_5
- _handleUnsupportedAssetCollectionFetchTypeForLocalIdentifier.pl_once_object_38
- _handleUnsupportedAssetCollectionFetchTypeForLocalIdentifier.pl_once_token_38
- _imagePickerPhotoLibrary
- _imagePickerPhotoLibraryLock
- _propertiesToFetch.pl_once_object_12
- _propertiesToFetch.pl_once_object_17
- _propertiesToFetch.pl_once_object_32
- _propertiesToFetch.pl_once_object_51
- _propertiesToFetch.pl_once_object_55
- _propertiesToFetch.pl_once_object_68
- _propertiesToFetch.pl_once_object_8
- _propertiesToFetch.pl_once_token_12
- _propertiesToFetch.pl_once_token_17
- _propertiesToFetch.pl_once_token_32
- _propertiesToFetch.pl_once_token_51
- _propertiesToFetch.pl_once_token_55
- _propertiesToFetch.pl_once_token_68
- _propertiesToFetch.pl_once_token_8
- _propertiesToFetchWithHint:.pl_once_object_4
- _propertiesToFetchWithHint:.pl_once_token_4
- _publicPHObjectChangeClasses.pl_once_object_18
- _publicPHObjectChangeClasses.pl_once_token_18
- _sharedLazyPhotoLibraryForCMM.pl_once_object_46
- _sharedLazyPhotoLibraryForCMM.pl_once_token_46
- _symbolic _____ So26PHAssetResourceFetchResultC6PhotosE5IndexV
- _type_layout_string So26PHAssetResourceFetchResultC6PhotosE5IndexV
- _uniqueObjectIDCache.pl_once_object_73
- _uniqueObjectIDCache.pl_once_token_73
CStrings:
+ "%@ %p initWithPhotoLibrary:%p"
+ "%@ is not a valid Ambient poster bundle"
+ "%@ should be an instance inheriting from %@, but it is %@"
+ "%@ should be an instance inheriting from %@, but it is nil"
+ "%@, config: %p"
+ "%@.bundle"
+ "%{public}@ %p closing (irreversible), reason: %{public}@ / %ld, deallocating=%d"
+ "%{public}@ %p invalidating everything (irreversible), reason: %{public}@ / %ld, wellKnownIdentifier=%td"
+ "+[PHObject objectIDsMatchingEntityFromObjectIDs:context:]"
+ "+[PHQuery combinedFetchRequestForQueries:]"
+ "-[PHAmbientPosterBundle ingestResourcesIntoPhotoLibrary:error:]_block_invoke"
+ "-[PHAmbientPosterSelection initWithAssetCloudIdentifiers:frequency:]"
+ "-[PHAmbientPosterSelection initWithMemoryType:memoryTitle:memorySubtitle:]"
+ "-[PHAmbientPosterSelection initWithSharedAlbumCloudIdentifiers:]"
+ "-[PHAmbientPosterSelection initWithSmartAlbumSubtypes:assetCollectionCloudIdentifiers:sharedAlbumCloudIdentifiers:peopleCloudIdentifiers:socialGroupCloudIdentifiers:frequency:]"
+ "-[PHAmbientPosterSelection initWithSmartAlbums:peopleCloudIdentifiers:frequency:]"
+ "-[PHAmbientPosterSelection init]"
+ "-[PHAssetCollectionChangeRequest applyMutationsToManagedObject:photoLibrary:error:]"
+ "-[PHAssetCreationRequestPlaceholderSupport _directUploadShareAssetAfterResourceDownloadInPhotoLibrary:]_block_invoke"
+ "-[PHAssetCreationRequestPlaceholderSupport _retrieveSharedStreamResourcesForSourceAsset:photoLibrary:]_block_invoke"
+ "-[PHAssetExportRequest _processResourcesAtFileURLs:forAsset:withOptions:progress:processingUnitCount:replacementLivePhotoPairingIdentifier:completion:]"
+ "-[PHChange _propagatePropertyNamesToSubentityNames:moc:]"
+ "-[PHChangeRequestHelper allowMutationToManagedObject:propertyKey:error:]"
+ "-[PHChangeValidationController _prepare]"
+ "-[PHCollectionListChangeRequest applyMutationsToManagedObject:photoLibrary:error:]"
+ "-[PHMemoryChangeRequest applyMutationsToManagedObject:photoLibrary:error:]"
+ "-[PHObjectDeleteValidator initWithEntityName:managedObjectContext:]"
+ "-[PHQuery _createFetchRequestIncludingBasePredicate:]"
+ "-[PHQuery effectivePredicateForPHClass:includingBasePredicate:]"
+ "-[PHShareAssetChangeRequestHelper addAssetsToCPLShare:creationOptionsPerAsset:withMomentSharePreview:withBatchCommentText:outKeyAssetIdentifier:outContainsEPPAssets:outCreatedSharePostPlaceholder:skipSharePost:]"
+ "-[PHSmartAlbumChangeRequest applyMutationsToManagedObject:photoLibrary:error:]"
+ "/Library/Caches/com.apple.xbs/<UUID>/TemporaryDirectory.<TMP>/Sources/Photos/Projects/PhotoKit/Sources/PHAmbientPosterBundle.m"
+ "/Library/Caches/com.apple.xbs/<UUID>/TemporaryDirectory.<TMP>/Sources/Photos/Projects/PhotoKit/Sources/PHAmbientPosterSelection.m"
+ "/Library/Caches/com.apple.xbs/<UUID>/TemporaryDirectory.<TMP>/Sources/Photos/Projects/PhotoKit/Sources/PHAssetExportRequest.m"
+ "1-min"
+ "10-min"
+ "3-min"
+ "30-min"
+ "60-min"
+ "<%@: %p, smart-albums: %@, memory-type: %@, frequency: %@, mode: %@, memoryTitle: %lu, memorySubtitle: %lu, smart-album-subtypes: %lu, collections: %lu, shared-albums: %lu, people+pets: %lu, social-groups: %lu, assets: %lu>"
+ "<%@: %p, type: %@, selection: %@, assets: %lu, version: %lu>"
+ "<%@: %p, variant: \"%@\", livePhotoAsStill: %d, allowRaw: %d, flattenSlomo: %d, stripLocation: %d, stripProvenance: %d, stripCaption: %d, stripAXDescription: %d, stripKeywords: %d, stripRating: %d, exportTitle: %d, assetBundle: %d, disableMetadataCorrections: %d, unmodifiedOriginals: %d>"
+ "Ambient Group"
+ "AmbientPoster"
+ "Archive extraction destination directory path exists but is not a directory %@"
+ "Asset playback style is unsupported for export."
+ "AssetResourceUploadJobConfiguration is not in correct state."
+ "Attempted to ingest a duplicate asset. Using existing asset identifier {public}%@"
+ "Destination for asset bundle already exists: '%@'"
+ "Did write cold-start asset bundle for asset %{public}@ to %{public}@"
+ "Download finished for source asset %@ (error: %@), going to call _updateManagedAssetAfterResourceDownload: for placeholder asset %@"
+ "Edited provenance asset has no full-size render to combine its provenance into"
+ "Encountered error during enumeration of ambient poster bundle at URL '%@' (%@)"
+ "Error creating ambient poster bundle: %{public}@"
+ "Error creating pebble bundle: %{public}@"
+ "Exceeded permitted number of AssetResourceUploadJobs."
+ "Failed to close the bundle archive for reading (%@)"
+ "Failed to close the bundle archive for writing (%@)"
+ "Failed to create PHAmbientPosterConfiguration from URL '%@' (%@)"
+ "Failed to create an ambient poster import source for URL '%@', resource count: %lu"
+ "Failed to decompress the bundle archive %@ (%@)"
+ "Failed to encode ambient poster configuration data at path:%@ error:%@"
+ "Failed to encode the bundle to archive (%@)"
+ "Failed to fetch assets for OS migration: %@"
+ "Failed to fetch assets for identifiers: %@"
+ "Failed to fetch face crops because the photo library was invalidated"
+ "Failed to get an asset identifier for ingested record %{public}@"
+ "Failed to import ambient poster resources for bundle '%@'\n%@"
+ "Failed to initialize an ambient poster bundle for URL '%@'"
+ "Failed to initialize an ambient poster bundle: no file at the provided URL '%@'"
+ "Failed to open the bundle archive for reading (%@)"
+ "Failed to open the bundle archive for writing (%@)"
+ "Failed to read ambient poster configuration data at path:%@ error:%@"
+ "Failed to remove ambient poster bundle archive at URL '%@' after failing to close it (%@)."
+ "Failed to remove ambient poster bundle archive at URL '%@' after unarchiving it (%@)."
+ "Failed to remove ambient poster bundle at '%@' after import. (%@)"
+ "Failed to remove decoded ambient poster bundle at URL '%@' after failing to close the archive (%@)."
+ "Failed to retrieve shared stream resource for source asset %{public}@: %@"
+ "Failed to set poster data for asset: %{public}@"
+ "Failed to unarchive ambient poster configuration data error:%@"
+ "Failed to update placeholder asset %{public}@ after source resources download: %@"
+ "Failed to update segmentation resource for assets: %{public}@, error: %{public}@"
+ "Failed to write ambient poster configuration data at path:%@ error:%@"
+ "Failed to write asset bundle (%@) to ambient poster bundle (%@) (%@)"
+ "Fetched %lu soon-to-be cold start assets"
+ "Found no shared stream resources to retrieve for source asset %{public}@, copy of placeholder asset %{public}@ will fail"
+ "H"
+ "Ignoring unusable contextual video thumbnail entry"
+ "Invalid PHAmbientPosterMemoryType: %ld"
+ "Invalid PHAmbientPosterMode: %ld"
+ "Invalid PHAmbientPosterShuffleFrequency: %ld"
+ "Invalid PHAmbientPosterType: %ld"
+ "Keeping placeholder asset %{public}@ - source resources never landed, so a later pass can still complete the copy"
+ "NOT %K IN %@"
+ "No AssetResourceUploadJobConfiguration is set for this change request."
+ "No PLPhotoLibrary for current queue (wellKnownIdentifier=%td, isSystemPhotoLibrary=%d, mainThread=%d, qos=%@)"
+ "No poster data found for asset: %{public}@"
+ "No primary resource in the resource bag. Cannot create asset."
+ "No resources left to copy from asset %@ (flattenLivePhoto=%d, bakeInAdjustments=%d)"
+ "No writable URL for contextual video thumbnail, skipping"
+ "Not direct uploading Share asset %@ after resource download - asset is missing or was not fully copied"
+ "OS migration estimate: failed to fetch thumbnail-only assets: %@"
+ "PHAmbientPosterBundle.m"
+ "PHAmbientPosterConfiguration.m"
+ "PHAssetExportRequestMetadataOperation PHAssetExportRequestAccessibilityDescriptionMetadataOperationForAssetWithOptions(PHAsset *__strong _Nonnull, PHAssetExportRequestOptions *__strong _Nonnull, PFMetadata *__strong _Nullable, NSString * _Nullable __autoreleasing * _Nullable)"
+ "PHAssetExportRequestMetadataOperation PHAssetExportRequestStarRatingMetadataOperationForAssetWithOptions(PHAsset *__strong _Nonnull, PHAssetExportRequestOptions *__strong _Nonnull, PFMetadata *__strong _Nullable, NSNumber * _Nullable __autoreleasing * _Nullable)"
+ "PHAssetExportRequestMetadataOperation PHAssetExportRequestTitleMetadataOperationForAssetWithOptions(PHAsset *__strong _Nonnull, PHAssetExportRequestOptions *__strong _Nonnull, PFMetadata *__strong _Nullable, NSString * _Nullable __autoreleasing * _Nullable)"
+ "PHFetchResult init with no fetch request; fetchError from %{public}s: %@\n\tself: %@"
+ "PHFindQueryContext: queryId: %lld, photoLibrary: %td, leo: %p, queryEmbeddingsCount: %tu, findOptions: %@, leoOptions: %@, embeddingRelevanceScoresByUUID: %@, lexemesForQueryByLexemeId: %@>"
+ "PHImportAmbientPosterSource.m"
+ "PHPhotosErrorCollectionShareNotEnabled"
+ "PHPhotosErrorShareNeedsToRequestAccess"
+ "PLImageWriterStashCameraJob"
+ "Pebble expunge after cold-start"
+ "PebbleBundle"
+ "PhotoKit Ingest Bridge: %{public}@ Unhandled job type %{public}@ for UUID: %{public}@"
+ "PhotoKit Ingest Bridge: Not stashing %{public}@, no asset UUID in job dictionary"
+ "PhotoKit Ingest Bridge: Not stashing burst job, no camera avalanche UUID in job dictionary"
+ "PlaceholderSharedStreamRetrieval-%@"
+ "Provenance asset needs a full-size render to carry its original's provenance, but none was selected"
+ "Publish cloud status update: %@"
+ "Refusing to initialize an ambient poster bundle due to version mismatch. Current version number is %d and bundle version number is %lu"
+ "Setting asset identifiers on configuration: %{public}@, %{public}@"
+ "Share participant has no UUID"
+ "Source resource download for placeholder asset %{public}@ finished with error: %@"
+ "Successfully ingested asset identifier %{public}@"
+ "The angel photo library URL must match the system photo library URL"
+ "There were exceptions during asset loading for ambient poster bundle (%@):\n%@"
+ "Unable to create archive extraction destination directory %@: %@"
+ "Wallpaper Group"
+ "Wallpaper Top Group"
+ "Will write cold-start asset bundle for asset %{public}@ to %{public}@"
+ "[PHAssetExportRequest] Adjusted processed provenance asset %{public}@ missing original or full-size photo URL."
+ "[PHAssetExportRequest] Asset %{public}@ is unprocessed provenance but we are missing the original photo."
+ "[PHAssetExportRequest] Cancelled while processing resources of asset: %{public}@"
+ "[PHAssetExportRequest] Changing state from \"%{public}@\" to \"%{public}@\" for asset: %{public}@"
+ "[PHAssetExportRequest] Error while processing resources of asset %{public}@: %@"
+ "[PHAssetExportRequest] Export request processing required for asset %{public}@: %{BOOL}d (metadataOperationLocation=%{public}@, metadataOperationProvenance=%{public}@, metadataOperationCaption=%{public}@, metadataOperationCaptionAccessibilityDescription=%{public}@, metadataOperationKeywords=%{public}@, metadataOperationStarRating=%{public}@, metadataOperationTitle=%{public}@, metadataChangeCustomDate=%{private}@, livePhotoMetadataFixup=%{BOOL}d producingNewFilesForExport=%{BOOL}d, options.variant=%{public}@, requiresSloMoFlattening=%{BOOL}d, videoExportPreset=%{public}@, type = %{public}@, needsReplacementLivePhotoIdentifier = %{BOOL}d %{public}@"
+ "[PHAssetExportRequest] Low disk space error while processing resources of asset %{public}@: %@"
+ "[PHAssetExportRequest] Performing additional processing of image resource of asset %{public}@"
+ "[PHAssetExportRequest] Performing additional processing of video resource of asset %{public}@"
+ "[PHAssetExportRequest] Performing slomo flattening of video resource of asset %{public}@"
+ "[PHAssetExportRequest] Performing video to GIF conversion of video resource of asset %{public}@"
+ "[PHAssetExportRequest] Processing retrieved file urls for compatibility and/or metadata corrections for asset: %{public}@"
+ "[PHAssetExportRequest] Returning provenanceMetadataOperation: %ld. Asset provenance state: %hi for asset %{public}@"
+ "[PHAssetExportRequest] Unable to create asset bundle at directory '%@' due to following error '%@'"
+ "[PHAssetExportRequest] Unable to create live photo bundle at '%@' due to following error '%@'"
+ "[PHAssetExportRequest] We processed fileURLs for asset %{public}@: %@.\nRemoving the DNG and remained with these fileURLs to share: %@"
+ "[PHAssetExportRequest][ContentProvenance] Provenance processing error while processing resources of asset %{public}@: %@"
+ "[PHCloudSharedAssetExportRequest] Unsupported playback style %ld, cannot export asset: %@"
+ "[PHResourceLocalAvailabilityRequest] Provenance asset needs its original carried into a full-size render, but none was selected for asset: %@, resources: %@, options: %@"
+ "[PHResourceLocalAvailabilityRequest] Routing provenance render to FullSizePhotoURLKey (keeping original in PhotoURLKey) for asset:%@"
+ "[RM] %@ Media metadata with version: %ld has no type string"
+ "[RM] %{public}@ video request was cancelled before library perform"
+ "[bundleURL.pathExtension isEqualToString:@\"bundle\"]"
+ "_processCPLStatusDidChange nil assetsd client"
+ "ambient-poster-%@.configuration"
+ "ambient-poster.configuration"
+ "asset.height"
+ "asset.width"
+ "assetCloudIdentifiers"
+ "assetCloudIdentifiers.count"
+ "assetCollectionCloudIdentifiers"
+ "assetIdentifiers.count > 0"
+ "bundle"
+ "cityscape"
+ "collections"
+ "com.apple.camera.lockscreen"
+ "configurationURL"
+ "daily"
+ "destinationFolderURL"
+ "destinationFolderURL.isFileURL"
+ "faceType"
+ "frequency"
+ "hasSmartAlbums || peopleCloudIdentifiers.count"
+ "landscape"
+ "lastEditedDate"
+ "live library unavailability"
+ "memories"
+ "memorySubtitle"
+ "memoryTitle"
+ "memoryType"
+ "mode"
+ "nil assetsd client"
+ "openAndWaitWithUpgrade short-circuiting on cached open failure %@; this PHPhotoLibrary instance will never reopen"
+ "peopleCloudIdentifiers"
+ "photoLibraryForCurrentQueueQoS nil (mainThread=%d, qos=%@, invalidated/valid: main=%d/%d userInitiated=%d/%d background=%d/%d)"
+ "posterSelection"
+ "posterType"
+ "previously-recorded bundle nil-library reason"
+ "record.importAsset"
+ "shared-album"
+ "sharedAlbumCloudIdentifiers"
+ "sharedAlbumCloudIdentifiers.count"
+ "smart-albums"
+ "smartAlbumSubtypes"
+ "smartAlbumSubtypes.count || assetCollectionCloudIdentifiers.count || sharedAlbumCloudIdentifiers.count || peopleCloudIdentifiers.count || socialGroupCloudIdentifiers.count"
+ "smartAlbums"
+ "socialGroupCloudIdentifiers"
+ "star rating"
+ "typeGroups != 0"
+ "v24@?0@\"PHAsset\"8@\"PFAssetBundle\"16"
+ "verifyBySelectingInPicker"
+ "void PHAssetExportRequestPerformMediaConversion(PHMediaFormatConversionSource *__strong, BOOL, BOOL, UTType * _Nullable __strong, PHAssetExportRequestMetadataOperation, CLLocation * _Nullable __strong, NSDate * _Nullable __strong, NSTimeZone * _Nullable __strong, PHAssetExportRequestMetadataOperation, NSString * _Nullable __strong, PHAssetExportRequestMetadataOperation, NSString * _Nullable __strong, PHAssetExportRequestMetadataOperation, NSArray<NSString *> * _Nullable __strong, PHAssetExportRequestMetadataOperation, NSNumber * _Nullable __strong, PHAssetExportRequestMetadataOperation, NSString * _Nullable __strong, PHAssetExportRequestMetadataOperation, NSURL *__strong, NSURL *__strong, NSURL *__strong, NSURL *__strong, BOOL, NSString * _Nullable __strong, NSProgress *__strong, int64_t, NSURL *__strong, BOOL, NSString *__strong, NSString * _Nullable __strong, void (^__strong)(NSURL * _Nullable __strong, NSError * _Nullable __strong))"
+ "void PHAssetExportRequestPerformSlomoFlattening(NSURL *__strong, NSURL *__strong, NSProgress *__strong, int64_t, NSURL *__strong, NSString *__strong, NSString *__strong, NSString *__strong, BOOL, PHAssetExportRequestMetadataOperation, CLLocation * _Nullable __strong, PHAssetExportRequestMetadataOperation, NSString * _Nullable __strong, PHAssetExportRequestMetadataOperation, NSString * _Nullable __strong, PHAssetExportRequestMetadataOperation, NSArray<NSString *> * _Nullable __strong, PHAssetExportRequestMetadataOperation, NSNumber * _Nullable __strong, PHAssetExportRequestMetadataOperation, NSString * _Nullable __strong, void (^__strong)(NSURL * _Nullable __strong, NSError * _Nullable __strong))"
- "%@ %p _invalidateEverythingWithReason:%@"
- "%K == nil OR %K >= %K"
- "%K > %@ AND %K.%K == NO"
- "+[PHAssetCreationRequest creationRequestForAssetCopyFromAsset:options:] API does not support copying cloud shared assets to non-share destinations"
- "<%@: %p, variant: \"%@\", livePhotoAsStill: %d, allowRaw: %d, flattenSlomo: %d, stripLocation: %d, stripProvenance: %d, stripCaption: %d, stripAXDescription: %d, stripKeywords: %d, assetBundle: %d, disableMetadataCorrections: %d, unmodifiedOriginals: %d>"
- "Cloud status changed: %@"
- "Configuration is not in correct state."
- "Download finished for source asset %@, going to call _updateManagedAssetAfterResourceDownload: for placeholder asset %@"
- "Edited provenance asset selected its original as a provenance source but has no full-size render to carry it"
- "Failed to update placeholder asset %@ after source resources download: %@"
- "Lemonade"
- "PHAssetExportRequestMetadataOperation PHAssetExportRequestAccessibilityDescriptionMetadataOperationForAssetWithOptions(PHAsset *__strong, PHAssetExportRequestOptions *__strong, PFMetadata *__strong, NSString * _Nullable __autoreleasing * _Nullable)"
- "PHFetchResult init with no fetch request, library not available, setting fetchError to %@\n\tself: %@"
- "PHFindQueryContext: queryId: %lld, photoLibrary: %td, leo: %p, queryEmbeddingsCount: %tu, findOptions: %@, leoOptions: %@, embeddingRelevanceScoresByUUID: %@, lexemesForQueryByLexemeId: %@, fetchedLexemeIDs: %@>"
- "PXFeedAssetContainerList"
- "PXFeedAssetsSectionInfo"
- "PXFeedCommentsSectionInfo"
- "PXFeedSubscriptionSectionInfo"
- "PhotoKit Ingest Bridge: Skipping Camera preview image job due to duplicate job from nebulad"
- "The image picker photo library URL must match the system photo library URL"
- "Too many jobs."
- "Unable to create asset bundle at directory '%@' due to following error '%@'"
- "Unable to create live photo bundle at '%@' due to following error '%@'"
- "Unable to make read-only imported file writeable with error: %@"
- "Unable to read file attributes at import downloaded file url, error: %@"
- "[PHAssetExportRequest] Adjusted processed provenance asset missing original or full-size photo URL."
- "[PHAssetExportRequest] Asset is unprocessed provenance but we are missing the original photo. "
- "[PHAssetExportRequest] Cancelled while processing resources"
- "[PHAssetExportRequest] Changing state from \"%{public}@\" to \"%{public}@\""
- "[PHAssetExportRequest] Error while processing resources: %@"
- "[PHAssetExportRequest] Export request processing required for asset %{public}@: %{BOOL}d (metadataOperationLocation=%{public}@, metadataOperationProvenance=%{public}@, metadataOperationCaption=%{public}@, metadataOperationCaptionAccessibilityDescription=%{public}@, metadataOperationKeywords=%{public}@, metadataChangeCustomDate=%{private}@, livePhotoMetadataFixup=%{BOOL}d producingNewFilesForExport=%{BOOL}d, options.variant=%{public}@, requiresSloMoFlattening=%{BOOL}d, videoExportPreset=%{public}@, type = %{public}@, needsReplacementLivePhotoIdentifier = %{BOOL}d %{public}@"
- "[PHAssetExportRequest] Low disk space error while processing resources: %@"
- "[PHAssetExportRequest] Processing retrieved file urls for compatibility and/or metadata corrections"
- "[PHAssetExportRequest] Returning provenanceMetadataOperation: %ld. Asset state: %hi"
- "[PHAssetExportRequest] We processed fileURLs %@. Removing the DNG and remained with these fileURLs to share: %@"
- "[PHResourceLocalAvailabilityRequest] Routing edited provenance render to FullSizePhotoURLKey (keeping original in PhotoURLKey) for asset:%@"
- "[PHResourceLocalAvailabilityRequest] Selected original as provenance source but no full-size render is available to carry it for asset: %@, resources: %@, options: %@"
- "cvtFileURL"
- "nil library"
- "void PHAssetExportRequestPerformMediaConversion(PHMediaFormatConversionSource *__strong, BOOL, BOOL, UTType * _Nullable __strong, PHAssetExportRequestMetadataOperation, CLLocation * _Nullable __strong, NSDate * _Nullable __strong, NSTimeZone * _Nullable __strong, PHAssetExportRequestMetadataOperation, NSString * _Nullable __strong, PHAssetExportRequestMetadataOperation, NSString * _Nullable __strong, PHAssetExportRequestMetadataOperation, NSArray<NSString *> * _Nullable __strong, PHAssetExportRequestMetadataOperation, NSURL *__strong, NSURL *__strong, NSURL *__strong, NSURL *__strong, BOOL, NSString * _Nullable __strong, NSProgress *__strong, int64_t, NSURL *__strong, BOOL, NSString *__strong, NSString * _Nullable __strong, void (^__strong)(NSURL * _Nullable __strong, NSError * _Nullable __strong))"
- "void PHAssetExportRequestPerformSlomoFlattening(NSURL *__strong, NSURL *__strong, NSProgress *__strong, int64_t, NSURL *__strong, NSString *__strong, NSString *__strong, NSString *__strong, BOOL, PHAssetExportRequestMetadataOperation, CLLocation * _Nullable __strong, PHAssetExportRequestMetadataOperation, NSString * _Nullable __strong, PHAssetExportRequestMetadataOperation, NSString * _Nullable __strong, PHAssetExportRequestMetadataOperation, NSArray<NSString *> * _Nullable __strong, void (^__strong)(NSURL * _Nullable __strong, NSError * _Nullable __strong))"
```
