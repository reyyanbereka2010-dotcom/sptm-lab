## MediaAnalysis

> `/System/Library/PrivateFrameworks/MediaAnalysis.framework/MediaAnalysis`

```diff

-435.79.1.5.0
-  __TEXT.__text: 0x46ac70
+460.12.1.0.0
+  __TEXT.__text: 0x4d1c0c
   __TEXT.__delay_stubs: 0xc0
-  __TEXT.__delay_helper: 0xa4
-  __TEXT.__objc_methlist: 0x22b90
+  __TEXT.__delay_helper: 0x284
+  __TEXT.__objc_methlist: 0x22d60
   __TEXT.__const: 0x16608
-  __TEXT.__gcc_except_tab: 0x647d0
-  __TEXT.__cstring: 0x1fda3
-  __TEXT.__oslogstring: 0x30bab
+  __TEXT.__gcc_except_tab: 0x686bc
+  __TEXT.__cstring: 0x2cef1
+  __TEXT.__oslogstring: 0x3312b
   __TEXT.__dlopen_cstrs: 0x4b8
   __TEXT.__ustring: 0x40
   __TEXT.__swift5_typeref: 0x9dc

   __TEXT.__swift_as_ret: 0x90
   __TEXT.__swift_as_cont: 0xd8
   __TEXT.__swift5_mpenum: 0x8
-  __TEXT.__unwind_info: 0x133c0
+  __TEXT.__unwind_info: 0x14100
   __TEXT.__eh_frame: 0x1a20
   __TEXT.__objc_stubs: 0x0
   __TEXT.__auth_stubs: 0x0
   __TEXT.__objc_classname: 0x0
   __TEXT.__objc_methname: 0x0
   __TEXT.__objc_methtype: 0x0
-  __DATA_CONST.__const: 0x7b50
-  __DATA_CONST.__objc_classlist: 0x15b8
+  __DATA_CONST.__const: 0x7c90
+  __DATA_CONST.__objc_classlist: 0x15c0
   __DATA_CONST.__objc_catlist: 0x1c8
   __DATA_CONST.__objc_protolist: 0x140
   __DATA_CONST.__objc_imageinfo: 0x8
   __DATA_CONST.__weak_got: 0x10
-  __DATA_CONST.__objc_selrefs: 0xf050
+  __DATA_CONST.__objc_selrefs: 0xf198
   __DATA_CONST.__objc_protorefs: 0x60
-  __DATA_CONST.__objc_superrefs: 0xfa0
-  __DATA_CONST.__objc_arraydata: 0x12c0
-  __DATA_CONST.__got: 0x2548
-  __AUTH_CONST.__const: 0x63a8
-  __AUTH_CONST.__cfstring: 0x1d500
-  __AUTH_CONST.__objc_const: 0x41a30
+  __DATA_CONST.__objc_superrefs: 0xfa8
+  __DATA_CONST.__objc_arraydata: 0x12c8
+  __DATA_CONST.__got: 0x2578
+  __AUTH_CONST.__const: 0x75e8
+  __AUTH_CONST.__cfstring: 0x1ed60
+  __AUTH_CONST.__objc_const: 0x41de8
   __AUTH_CONST.__weak_auth_got: 0x80
-  __AUTH_CONST.__objc_floatobj: 0x2f0
-  __AUTH_CONST.__objc_arrayobj: 0xcf0
+  __AUTH_CONST.__objc_floatobj: 0x300
+  __AUTH_CONST.__objc_arrayobj: 0xd08
   __AUTH_CONST.__objc_doubleobj: 0x490
-  __AUTH_CONST.__objc_intobj: 0x38b8
+  __AUTH_CONST.__objc_intobj: 0x3930
   __AUTH_CONST.__objc_dictobj: 0xc8
-  __AUTH_CONST.__auth_got: 0x2568
+  __AUTH_CONST.__auth_got: 0x2590
   __AUTH_CONST.__auth_ptr: 0x0
-  __AUTH.__objc_data: 0x2f0
-  __AUTH.__data: 0x118
+  __AUTH.__objc_data: 0x50
   __AUTH.__thread_vars: 0x30
   __AUTH.__thread_bss: 0x10
-  __DATA.__objc_ivar: 0x3690
-  __DATA.__data: 0x1efc
-  __DATA.__bss: 0x30d9
+  __DATA.__objc_ivar: 0x36e0
+  __DATA.__data: 0xfb0
+  __DATA.__bss: 0x34d9
   __DATA.__common: 0x3c1
-  __DATA_DIRTY.__objc_data: 0xdc28
-  __DATA_DIRTY.__data: 0x2b0
-  __DATA_DIRTY.__bss: 0x758
+  __DATA_DIRTY.__objc_data: 0xdf18
+  __DATA_DIRTY.__data: 0x1410
+  __DATA_DIRTY.__bss: 0x958
   __DATA_DIRTY.__common: 0x30
   - /System/Library/Frameworks/AVFAudio.framework/AVFAudio
   - /System/Library/Frameworks/AVFoundation.framework/AVFoundation

   - /usr/lib/swift/libswift_Concurrency.dylib
   - /usr/lib/swift/libswiftos.dylib
   - /usr/lib/swift/libswiftsimd.dylib
-  Functions: 16454
-  Symbols:   28100
+  Functions: 20216
+  Symbols:   28628
   CStrings:  0
 
Symbols:
+ +[PHPhotoLibrary(MediaAnalysis) mad_isInitialAnalysisPass]
+ +[VCPMovieAssetWriter assetWriterWithURL:andTrack:andBitrate:withOutputSize:enableAudio:enableStyle:hasStyleApplied:enableTextureStyle:]
+ -[MADHKSVClip generativeMetrics]
+ -[MADHKSVClip setGenerativeMetrics:]
+ -[MADHKSVGenerativeMetrics copyWithZone:]
+ -[MADHKSVGenerativeMetrics pccProcessingDurationMilliseconds]
+ -[MADHKSVGenerativeMetrics pccVideoCaptionDurationMilliseconds]
+ -[MADHKSVGenerativeMetrics pccVideoDecodeDurationMilliseconds]
+ -[MADHKSVGenerativeMetrics pccVideoEmbeddingDurationMilliseconds]
+ -[MADHKSVGenerativeMetrics pccVideoGatingDurationMilliseconds]
+ -[MADHKSVGenerativeMetrics setPccProcessingDurationMilliseconds:]
+ -[MADHKSVGenerativeMetrics setPccVideoCaptionDurationMilliseconds:]
+ -[MADHKSVGenerativeMetrics setPccVideoDecodeDurationMilliseconds:]
+ -[MADHKSVGenerativeMetrics setPccVideoEmbeddingDurationMilliseconds:]
+ -[MADHKSVGenerativeMetrics setPccVideoGatingDurationMilliseconds:]
+ -[MADSharedTextTokenizer tokenIDsForText:offsets:]
+ -[MADTextTokenizationTask processInput:resource:computeOffsets:tokenIDs:tokenOffsets:error:]
+ -[MADTextureStyleMetaAnalyzer .cxx_destruct]
+ -[MADTextureStyleMetaAnalyzer initWithRequestAnalyses:formatDescription:]
+ -[MADTextureStyleMetaAnalyzer privateResults]
+ -[MADTextureStyleMetaAnalyzer processMetadataGroup:flags:]
+ -[PHAsset(MediaAnalysisTUProcessing) mad_hasContentClassificationPassport]
+ -[VCPFullAnalysisURLProcessingTask dealloc]
+ -[VCPHomeKitAnalysisSession processWithVideoFragments:previousAnalysis:captionFrameCount:embeddingOnly:clientPrompt:clientLocale:faceMetadata:captionOverride:decodeTargetMaxResolution:completionHandler:]
+ -[VCPHomeKitAnalysisSession requestGenerativeProcessingWithClipID:previousAnalysis:fragmentTimeRange:embeddingOnly:clientPrompt:clientLocale:completionHandler:]
+ -[VCPHomeMaintenanceTask _runResidentMaintenanceWithResults:error:]
+ -[VCPMediaAnalysisService submitDatabaseRestoreFastPassProcessingWithCompletionHandler:]
+ -[VCPMediaAnalysisService submitPhotosFaceFastPassProcessingForPhotoLibraryURL:withCompletionHandler:]
+ -[VCPMediaAnalysisService submitPhotosSceneFastPassProcessingForPhotoLibraryURL:withCompletionHandler:]
+ -[VCPMediaAnalysisService submitPhotosTUFastPassProcessingForPhotoLibraryURL:withCompletionHandler:]
+ -[VCPMovieAnalyzer initWithPHAsset:withPausedAnalysis:forAnalysisTypes:downloadedResourceURL:]
+ -[VCPMovieAssetWriter addSkinPixelBuffer:withTime:withAttachment:]
+ -[VCPMovieAssetWriter addTextureStyleInfoData:timerange:]
+ -[VCPMovieAssetWriter initWithURL:andTrack:andBitrate:withOutputSize:enableAudio:enableStyle:hasStyleApplied:enableTextureStyle:]
+ -[VCPMovieAssetWriter popSkinSample]
+ -[VCPMovieAssetWriter pushSkinSample:]
+ -[VCPMovieAssetWriter setupSkinTrack]
+ -[VCPVideoInterpolator createMetadataItem:identifier:timerange:]
+ -[VCPVideoInterpolator createSkinTrackDecoder:timerange:]
+ -[VCPVideoInterpolator createTextureStyleInfoMetadata:timerange:]
+ -[VCPVideoInterpolator deserializeMetadata:faceROIs:]
+ -[VCPVideoInterpolator enableTextureStyle]
+ -[VCPVideoInterpolator faceROIRect:fromDictionary:]
+ -[VCPVideoInterpolator findIntraFrameList:into:]
+ -[VCPVideoInterpolator hasIntraFrameAtEndBoundary]
+ -[VCPVideoInterpolator interpolateSkinMap]
+ GCC_except_table249
+ GCC_except_table276
+ GCC_except_table294
+ GCC_except_table303
+ GCC_except_table312
+ GCC_except_table325
+ GCC_except_table328
+ GCC_except_table331
+ GCC_except_table334
+ GCC_except_table337
+ GCC_except_table340
+ GCC_except_table343
+ GCC_except_table346
+ GCC_except_table356
+ GCC_except_table365
+ GCC_except_table374
+ GCC_except_table392
+ GCC_except_table401
+ GCC_except_table410
+ GCC_except_table437
+ GCC_except_table441
+ GCC_except_table444
+ GCC_except_table453
+ GCC_except_table455
+ GCC_except_table462
+ GCC_except_table464
+ GCC_except_table467
+ GCC_except_table470
+ GCC_except_table473
+ GCC_except_table476
+ GCC_except_table480
+ GCC_except_table493
+ GCC_except_table496
+ GCC_except_table499
+ GCC_except_table502
+ GCC_except_table505
+ GCC_except_table508
+ GCC_except_table509
+ GCC_except_table513
+ GCC_except_table516
+ GCC_except_table519
+ GCC_except_table521
+ GCC_except_table522
+ GCC_except_table525
+ GCC_except_table527
+ GCC_except_table528
+ GCC_except_table530
+ GCC_except_table531
+ GCC_except_table534
+ GCC_except_table535
+ GCC_except_table536
+ GCC_except_table538
+ GCC_except_table539
+ GCC_except_table541
+ GCC_except_table542
+ _CMFormatDescriptionGetExtension
+ _MediaAnalysisMetaTSInfoResultsKey
+ _MediaAnalysisMetaTSResultsKey
+ _NSClassFromString
+ _OBJC_CLASS_$_MADTextureStyleMetaAnalyzer
+ _OBJC_CLASS_$_MADTokenEmbedding
+ _OBJC_CLASS_$_PNAssetCurationUtilities$loadHelper_x8
+ _OBJC_CLASS_$_PNPersonClusterManager$loadHelper_x8
+ _OBJC_CLASS_$_PNPersonPromoter$loadHelper_x25
+ _OBJC_CLASS_$_PNPersonPromoter$loadHelper_x8
+ _OBJC_CLASS_$_PNPersonPromoter$loadHelper_x8$for$_MADPersonPromoterHasProcessedForLibrary+4
+ _OBJC_IVAR_$_MADHKSVClip._generativeMetrics
+ _OBJC_IVAR_$_MADHKSVGenerativeMetrics._pccProcessingDurationMilliseconds
+ _OBJC_IVAR_$_MADHKSVGenerativeMetrics._pccVideoCaptionDurationMilliseconds
+ _OBJC_IVAR_$_MADHKSVGenerativeMetrics._pccVideoDecodeDurationMilliseconds
+ _OBJC_IVAR_$_MADHKSVGenerativeMetrics._pccVideoEmbeddingDurationMilliseconds
+ _OBJC_IVAR_$_MADHKSVGenerativeMetrics._pccVideoGatingDurationMilliseconds
+ _OBJC_IVAR_$_MADTextureStyleMetaAnalyzer._results
+ _OBJC_IVAR_$_VCPFullAnalysisURLProcessingTask._started
+ _OBJC_IVAR_$_VCPMovieAssetWriter._enableTextureStyle
+ _OBJC_IVAR_$_VCPMovieAssetWriter._skinDequeueSemaphore
+ _OBJC_IVAR_$_VCPMovieAssetWriter._skinEnqueueSemaphore
+ _OBJC_IVAR_$_VCPMovieAssetWriter._skinInput
+ _OBJC_IVAR_$_VCPMovieAssetWriter._skinQueue
+ _OBJC_IVAR_$_VCPMovieAssetWriter._skinsampleQueue
+ _OBJC_IVAR_$_VCPMovieAssetWriter._textureStyleInfoAdaptor
+ _OBJC_IVAR_$_VCPVideoInterpolator._enableTextureStyle
+ _OBJC_IVAR_$_VCPVideoInterpolator._previousTextureStyleMetadata
+ _OBJC_IVAR_$_VCPVideoInterpolator._stylesMetadataInterpolator
+ _OBJC_IVAR_$_VCPVideoInterpolator._textureStyleMetadata
+ _OBJC_IVAR_$_VCPVideoInterpolator._videoOutputTimeline
+ _OBJC_METACLASS_$_MADTextureStyleMetaAnalyzer
+ _PNPersonPromoterVersion$loadHelper_x8
+ _VCPAnalyticsField17246HKSVProcessingConsecutiveIndex
+ _VCPAnalyticsField17246HKSVProcessingCountPreviousRequestsPendingWhenAdmitted
+ _VCPAnalyticsField17246HKSVProcessingDidGlobalLastClipIDMismatchPredecessor
+ _VCPAnalyticsField17246HKSVProcessingDidLapseConsecutiveWindow
+ _VCPAnalyticsField17246HKSVProcessingFragmentTotalDurationMilliseconds
+ _VCPAnalyticsField17246HKSVProcessingPendingPredecessorElapsedMilliseconds
+ _VCPAnalyticsField17246HKSVProcessingPreviousConsecutiveStatus
+ _VCPAnalyticsField17246HKSVProcessingPreviousOSStatus
+ _VCPAnalyticsField17246HKSVProcessingRetryCount
+ _VCPAnalyticsField17246HKSVProcessingRetryDelayBucket
+ _VCPAnalyticsFieldNumberOfAssetsThumbnailSufficient
+ _VCPAnalyticsFieldNumberOfAssetsThumbnailTooSmall
+ _VCPAnalyticsFieldTimeFetchingFullInSeconds
+ _VCPAnalyticsFieldTimeFetchingGatingInSeconds
+ _VCPAnalyticsFieldTimePreparingFullInSeconds
+ _VCPAnalyticsFieldTimePreparingGatingInSeconds
+ _VCPAnalyticsFieldTimePublishingFullInSeconds
+ _VCPAnalyticsFieldTimePublishingGatingInSeconds
+ __OBJC_$_INSTANCE_METHODS_MADTextureStyleMetaAnalyzer
+ __OBJC_$_INSTANCE_VARIABLES_MADTextureStyleMetaAnalyzer
+ __OBJC_CLASS_RO_$_MADTextureStyleMetaAnalyzer
+ __OBJC_METACLASS_RO_$_MADTextureStyleMetaAnalyzer
+ __ZN17MAAssetByteStream10InitializeEmPFiPv7CFRangePPK8__CFDataES0_
+ __ZN17MAAssetByteStream11SetPropertyEPK10__CFStringPKv
+ __ZN17MAAssetByteStream14LengthAtOffsetExPx
+ __ZN22VCPPerformanceReporter14LogMeasurementEPKcy
+ __ZN5Darts15DoubleArrayImplIvvivE10copy_arrayEPKvm
+ __ZNK5Darts15DoubleArrayImplIvvivE8validateEi
+ __ZNKSt3__110__function6__funcIZNK13sentencepiece3bpe5Model12SampleEncodeENS_17basic_string_viewIcNS_11char_traitsIcEEEEfE3$_0FvS8_PNS_6vectorINS_4pairIS8_iEENS_9allocatorISC_EEEEiEE11target_typeEv
+ __ZNKSt3__110__function6__funcIZNK13sentencepiece3bpe5Model12SampleEncodeENS_17basic_string_viewIcNS_11char_traitsIcEEEEfE3$_0FvS8_PNS_6vectorINS_4pairIS8_iEENS_9allocatorISC_EEEEiEE6targetERKSt9type_info
+ __ZNKSt3__110__function6__funcIZNK13sentencepiece3bpe5Model12SampleEncodeENS_17basic_string_viewIcNS_11char_traitsIcEEEEfE3$_0FvS8_PNS_6vectorINS_4pairIS8_iEENS_9allocatorISC_EEEEiEE7__cloneEPNS0_6__baseISH_EE
+ __ZNKSt3__110__function6__funcIZNK13sentencepiece3bpe5Model12SampleEncodeENS_17basic_string_viewIcNS_11char_traitsIcEEEEfE3$_0FvS8_PNS_6vectorINS_4pairIS8_iEENS_9allocatorISC_EEEEiEE7__cloneEv
+ __ZNKSt3__18functionIFvNS_17basic_string_viewIcNS_11char_traitsIcEEEEPNS_6vectorINS_4pairIS4_iEENS_9allocatorIS7_EEEEiEEclES4_SB_i
+ __ZNSt3__110__function12__value_funcIFvNS_17basic_string_viewIcNS_11char_traitsIcEEEEPNS_6vectorINS_4pairIS5_iEENS_9allocatorIS8_EEEEiEE4swapB9fqe220106ERSE_
+ __ZNSt3__110__function12__value_funcIFvNS_17basic_string_viewIcNS_11char_traitsIcEEEEPNS_6vectorINS_4pairIS5_iEENS_9allocatorIS8_EEEEiEED2B9fqe220106Ev
+ __ZNSt3__110__function6__funcIZNK13sentencepiece3bpe5Model12SampleEncodeENS_17basic_string_viewIcNS_11char_traitsIcEEEEfE3$_0FvS8_PNS_6vectorINS_4pairIS8_iEENS_9allocatorISC_EEEEiEE18destroy_deallocateEv
+ __ZNSt3__110__function6__funcIZNK13sentencepiece3bpe5Model12SampleEncodeENS_17basic_string_viewIcNS_11char_traitsIcEEEEfE3$_0FvS8_PNS_6vectorINS_4pairIS8_iEENS_9allocatorISC_EEEEiEE7destroyEv
+ __ZNSt3__110__function6__funcIZNK13sentencepiece3bpe5Model12SampleEncodeENS_17basic_string_viewIcNS_11char_traitsIcEEEEfE3$_0FvS8_PNS_6vectorINS_4pairIS8_iEENS_9allocatorISC_EEEEiEED0Ev
+ __ZNSt3__110__function6__funcIZNK13sentencepiece3bpe5Model12SampleEncodeENS_17basic_string_viewIcNS_11char_traitsIcEEEEfE3$_0FvS8_PNS_6vectorINS_4pairIS8_iEENS_9allocatorISC_EEEEiEED1Ev
+ __ZNSt3__110__function6__funcIZNK13sentencepiece3bpe5Model12SampleEncodeENS_17basic_string_viewIcNS_11char_traitsIcEEEEfE3$_0FvS8_PNS_6vectorINS_4pairIS8_iEENS_9allocatorISC_EEEEiEEclEOS8_OSG_Oi
+ __ZTINSt3__110__function6__baseIFvNS_17basic_string_viewIcNS_11char_traitsIcEEEEPNS_6vectorINS_4pairIS5_iEENS_9allocatorIS8_EEEEiEEE
+ __ZTINSt3__110__function6__funcIZNK13sentencepiece3bpe5Model12SampleEncodeENS_17basic_string_viewIcNS_11char_traitsIcEEEEfE3$_0FvS8_PNS_6vectorINS_4pairIS8_iEENS_9allocatorISC_EEEEiEEE
+ __ZTSNSt3__110__function6__baseIFvNS_17basic_string_viewIcNS_11char_traitsIcEEEEPNS_6vectorINS_4pairIS5_iEENS_9allocatorIS8_EEEEiEEE
+ __ZTSNSt3__110__function6__funcIZNK13sentencepiece3bpe5Model12SampleEncodeENS_17basic_string_viewIcNS_11char_traitsIcEEEEfE3$_0FvS8_PNS_6vectorINS_4pairIS8_iEENS_9allocatorISC_EEEEiEEE
+ __ZTVNSt3__110__function6__funcIZNK13sentencepiece3bpe5Model12SampleEncodeENS_17basic_string_viewIcNS_11char_traitsIcEEEEfE3$_0FvS8_PNS_6vectorINS_4pairIS8_iEENS_9allocatorISC_EEEEiEEE
+ __ZZ103+[VCPAnalysisProgressQuery reportProgressForPhotoLibrary:taskID:logMessage:cancelOrExtendTimeoutBlock:]E4once
+ __ZZ103+[VCPAnalysisProgressQuery reportProgressForPhotoLibrary:taskID:logMessage:cancelOrExtendTimeoutBlock:]E7enabled
+ __ZZ131-[VCPPhotosQuickFaceIdentificationManager _generatePersonsModelWithExtendTimeoutBlock:cancel:evaluationMode:allowUnverifiedPerson:]E10fetchLimit
+ __ZZ131-[VCPPhotosQuickFaceIdentificationManager _generatePersonsModelWithExtendTimeoutBlock:cancel:evaluationMode:allowUnverifiedPerson:]E4once
+ __ZZ27+[VCPPreAnalyzer _allowANE]E4once
+ __ZZ27+[VCPPreAnalyzer _allowANE]E7allowed
+ __ZZ27+[VCPPreAnalyzer _useR14J9]E4once
+ __ZZ27+[VCPPreAnalyzer _useR14J9]E7include
+ __ZZ27VCPBaseRetryIntervalSecondsE13retryInterval
+ __ZZ27VCPBaseRetryIntervalSecondsE4once
+ __ZZ28+[VCPPreAnalyzer _includeCN]E4once
+ __ZZ28+[VCPPreAnalyzer _includeCN]E7include
+ __ZZ28+[VCPPreAnalyzer _includeDO]E4once
+ __ZZ28+[VCPPreAnalyzer _includeDO]E7include
+ __ZZ28+[VCPPreAnalyzer _includeGV]E4once
+ __ZZ28+[VCPPreAnalyzer _includeLM]E4once
+ __ZZ28+[VCPPreAnalyzer _includeLM]E7include
+ __ZZ28+[VCPPreAnalyzer _includePA]E4once
+ __ZZ28+[VCPPreAnalyzer _includePA]E7include
+ __ZZ28+[VCPPreAnalyzer _includeSE]E4once
+ __ZZ28+[VCPPreAnalyzer _includeSE]E7include
+ __ZZ28+[VCPPreAnalyzer _includeSO]E4once
+ __ZZ28+[VCPPreAnalyzer _includeSO]E7include
+ __ZZ28+[VCPPreAnalyzer _includeWP]E4once
+ __ZZ28+[VCPPreAnalyzer _includeWP]E7include
+ __ZZ29+[VCPPreAnalyzer _includeDMF]E4once
+ __ZZ29+[VCPPreAnalyzer _includeDMF]E7include
+ __ZZ29+[VCPPreAnalyzer _includeIVS]E4once
+ __ZZ29+[VCPPreAnalyzer _includeSDG]E4once
+ __ZZ29+[VCPPreAnalyzer _includeSDG]E7include
+ __ZZ30+[VCPPreAnalyzer _includeMeme]E4once
+ __ZZ30+[VCPPreAnalyzer _includeMeme]E7include
+ __ZZ30+[VCPPreAnalyzer _includeNSFW]E4once
+ __ZZ30+[VCPPreAnalyzer _includeNSFW]E7include
+ __ZZ31+[VCPFaceCropManager _allowANE]E4once
+ __ZZ31+[VCPFaceCropManager _allowANE]E7allowed
+ __ZZ32+[VCPPreAnalyzer _getSHRevision]E4once
+ __ZZ33+[VCPImageManager loggingEnabled]E4once
+ __ZZ33+[VCPImageManager loggingEnabled]E7enabled
+ __ZZ33+[VCPVideoInterpolator isEnabled]E4once
+ __ZZ33+[VCPVideoInterpolator isEnabled]E6enable
+ __ZZ33VCPMADUnifiedBackgroundProcessingE4once
+ __ZZ33VCPPersonFaceVIPMatchingThresholdE4once
+ __ZZ33VCPPersonFaceVIPMatchingThresholdE9threshold
+ __ZZ34+[VCPPreAnalyzer _includeDocument]E4once
+ __ZZ34+[VCPPreAnalyzer _includeDocument]E7include
+ __ZZ34+[VCPPreAnalyzer _includeRotation]E4once
+ __ZZ34+[VCPPreAnalyzer _includeRotation]E7include
+ __ZZ35+[VCPPreAnalysisRequests includeCN]E4once
+ __ZZ35+[VCPPreAnalysisRequests includeCN]E7include
+ __ZZ35+[VCPPreAnalysisRequests includeDO]E4once
+ __ZZ35+[VCPPreAnalysisRequests includeDO]E7include
+ __ZZ35+[VCPPreAnalysisRequests includeGV]E4once
+ __ZZ35+[VCPPreAnalysisRequests includeLM]E4once
+ __ZZ35+[VCPPreAnalysisRequests includeLM]E7include
+ __ZZ35+[VCPPreAnalysisRequests includePA]E4once
+ __ZZ35+[VCPPreAnalysisRequests includePA]E7include
+ __ZZ35+[VCPPreAnalysisRequests includeSE]E4once
+ __ZZ35+[VCPPreAnalysisRequests includeSE]E7include
+ __ZZ35+[VCPPreAnalysisRequests includeSO]E4once
+ __ZZ35+[VCPPreAnalysisRequests includeSO]E7include
+ __ZZ35+[VCPPreAnalysisRequests includeWP]E4once
+ __ZZ35+[VCPPreAnalysisRequests includeWP]E7include
+ __ZZ36+[PHAsset(VCPPHFaces) vcp_usePHFace]E3use
+ __ZZ36+[PHAsset(VCPPHFaces) vcp_usePHFace]E4once
+ __ZZ36+[VCPFullVideoAnalyzer enableMoflow]E4once
+ __ZZ36+[VCPFullVideoAnalyzer enableMoflow]E6enable
+ __ZZ36+[VCPPreAnalysisRequests includeDMF]E4once
+ __ZZ36+[VCPPreAnalysisRequests includeDMF]E7include
+ __ZZ36+[VCPPreAnalysisRequests includeIVS]E4once
+ __ZZ36+[VCPPreAnalysisRequests includeSDG]E4once
+ __ZZ36+[VCPPreAnalysisRequests includeSDG]E7include
+ __ZZ36+[VCPVideoSceneClassifier _allowANE]E4once
+ __ZZ36+[VCPVideoSceneClassifier _allowANE]E7allowed
+ __ZZ37+[VCPFaceAnalyzer _faceprintFastMode]E4once
+ __ZZ37+[VCPFaceAnalyzer _faceprintFastMode]E8fastMode
+ __ZZ37+[VCPFreeFormSearch getMinSimilarity]E4once
+ __ZZ37+[VCPFreeFormSearch getSearchTesting]E13searchTesting
+ __ZZ37+[VCPFreeFormSearch getSearchTesting]E4once
+ __ZZ37+[VCPPreAnalysisRequests includeJunk]E4once
+ __ZZ37+[VCPPreAnalysisRequests includeJunk]E7include
+ __ZZ37+[VCPPreAnalysisRequests includeMeme]E4once
+ __ZZ37+[VCPPreAnalysisRequests includeMeme]E7include
+ __ZZ37+[VCPPreAnalysisRequests includeNSFW]E4once
+ __ZZ37+[VCPPreAnalysisRequests includeNSFW]E7include
+ __ZZ38+[VCPHandGestureClassifier enableFlip]E4once
+ __ZZ38+[VCPHandGestureClassifier enableFlip]E6enable
+ __ZZ39+[VCPImageHandsAnalyzer getExtendRatio]E11extendRatio
+ __ZZ39+[VCPImageHandsAnalyzer getExtendRatio]E4once
+ __ZZ39+[VCPImageManager _exportReencodedJPEG]E19exportReencodedJPEG
+ __ZZ39+[VCPImageManager _exportReencodedJPEG]E4once
+ __ZZ39+[VCPRequest useHandsLitePoseForVision]E28enableHandsLitePoseForVision
+ __ZZ39+[VCPRequest useHandsLitePoseForVision]E4once
+ __ZZ39+[VCPTextEncoder useCSULanguageEncoder]E3use
+ __ZZ39+[VCPTextEncoder useCSULanguageEncoder]E4once
+ __ZZ40+[MADSharedTextEncoder textEncoderLimit]E16textEncoderLimit
+ __ZZ40+[MADSharedTextEncoder textEncoderLimit]E4once
+ __ZZ40+[VCPFaceIDModel newMutablePersonsModel]E36maximumTrainingFaceprintsPerIdentity
+ __ZZ40+[VCPFaceIDModel newMutablePersonsModel]E4once
+ __ZZ41+[VCPMovieAnalyzer persistAudioEmbedding]E4once
+ __ZZ41+[VCPMovieAnalyzer persistAudioEmbedding]E7persist
+ __ZZ41+[VCPPreAnalysisRequests includeDocument]E4once
+ __ZZ41+[VCPPreAnalysisRequests includeDocument]E7include
+ __ZZ41+[VCPPreAnalysisRequests includeRotation]E4once
+ __ZZ41+[VCPPreAnalysisRequests includeRotation]E7include
+ __ZZ41+[VCPSceneprintDescriptor usePHAssetData]E3use
+ __ZZ41+[VCPSceneprintDescriptor usePHAssetData]E4once
+ __ZZ41+[VCPVideoInterpolator getFRCQualityMode]E10once_token
+ __ZZ41+[VCPVideoInterpolator getFRCQualityMode]E4mode
+ __ZZ42+[PHAsset(VCPPHFaces) mad_peopleThreshold]E4once
+ __ZZ42+[PHAsset(VCPPHFaces) mad_peopleThreshold]E9threshold
+ __ZZ42+[VCPImageHumanPoseAnalyzer saveKeypoints]E4once
+ __ZZ42+[VCPImageHumanPoseAnalyzer saveKeypoints]E4save
+ __ZZ42+[VCPMADMLScalingTask getDownsamplingMode]E10once_token
+ __ZZ42+[VCPMADMLScalingTask getDownsamplingMode]E4mode
+ __ZZ42+[VCPMovieAnalyzer enableAudioVideoFusion]E4once
+ __ZZ42+[VCPVideoCNNAnalyzer adaptiveSegmentType]E4once
+ __ZZ42+[VCPVideoCNNAnalyzer adaptiveSegmentType]E4type
+ __ZZ42+[VCPVideoCNNAnalyzer isMUBackboneEnabled]E4once
+ __ZZ43+[VCPAnalysisProgressQuery _screenProgress]E4once
+ __ZZ43+[VCPAnalysisProgressQuery _screenProgress]E7enabled
+ __ZZ43+[VCPMovieAnalyzer shouldProcessAudioAsync]E16shouldAsyncAudio
+ __ZZ43+[VCPMovieAnalyzer shouldProcessAudioAsync]E4once
+ __ZZ43+[VCPPreAnalysisRequests sharpnessRevision]E4once
+ __ZZ43+[VCPVideoCNNAnalyzer forcePersonDetection]E20forcePersonDetection
+ __ZZ43+[VCPVideoCNNAnalyzer forcePersonDetection]E4once
+ __ZZ43+[VCPVideoCNNAnalyzer isMLHighlightEnabled]E20isMLHighlightEnabled
+ __ZZ43+[VCPVideoCNNAnalyzer isMLHighlightEnabled]E4once
+ __ZZ44+[VCPFaceIDModel petClassificationThreshold]E4once
+ __ZZ44+[VCPFaceIDModel petClassificationThreshold]E9threshold
+ __ZZ44+[VCPMediaAnalyzer includeTorsoOnlyForOneUP]E4once
+ __ZZ44+[VCPMediaAnalyzer includeTorsoOnlyForOneUP]E7include
+ __ZZ44+[VCPMovieAnalyzer MaxNumThumbnailsPerVideo]E4once
+ __ZZ44+[VCPMovieAnalyzer MaxNumThumbnailsPerVideo]E6maxNum
+ __ZZ44+[VCPMovieAnalyzer getMaximumHighlightInSec]E4once
+ __ZZ44+[VCPPhotosAutoCounterWorker _dumpFaceprint]E4dump
+ __ZZ44+[VCPPhotosAutoCounterWorker _dumpFaceprint]E4once
+ __ZZ44+[VCPVideoInterpolator allowMultipleFormats]E4once
+ __ZZ44+[VCPVideoInterpolator allowMultipleFormats]E5allow
+ __ZZ44+[VCPVideoInterpolator processTextureStyles]E4once
+ __ZZ45+[VCPFaceAnalyzer _smallFaceWarningThreshold]E4once
+ __ZZ45+[VCPFaceAnalyzer _smallFaceWarningThreshold]E9threshold
+ __ZZ45+[VCPHandGestureMitigator getMinTiltingAngle]E4once
+ __ZZ45+[VCPHandGestureMitigator getMinTiltingAngle]E8minAngle
+ __ZZ45+[VCPMovieAnalyzer getEnableMovieHumanAction]E4once
+ __ZZ45+[VCPMovieAnalyzer getEnableMovieHumanAction]E6enable
+ __ZZ45+[VCPVideoInterpolator allowDetectSingleDrop]E16detectSingleDrop
+ __ZZ45+[VCPVideoInterpolator allowDetectSingleDrop]E4once
+ __ZZ45+[VCPVideoStabilizer saveStabilizationRecipe]E4once
+ __ZZ45+[VCPVideoStabilizer saveStabilizationRecipe]E6enable
+ __ZZ46+[PHAsset(VCPPHFaces) vcp_usePHFaceExpression]E3use
+ __ZZ46+[PHAsset(VCPPHFaces) vcp_usePHFaceExpression]E4once
+ __ZZ46+[VCPHandGestureMitigator getMinHandFaceRatio]E4once
+ __ZZ46+[VCPHandGestureMitigator getMinHandFaceRatio]E5ratio
+ __ZZ46+[VCPImageCaptionAnalyzer greedySearchEnabled]E4once
+ __ZZ46+[VCPImageCaptionAnalyzer greedySearchEnabled]E7enabled
+ __ZZ46+[VCPPhotoAnalyzer isLivePhotoKeyFrameEnabled]E26isLivePhotoKeyFrameEnabled
+ __ZZ46+[VCPPhotoAnalyzer isLivePhotoKeyFrameEnabled]E4once
+ __ZZ46+[VCPPreAnalyzer _enableSceneAssetConcurrency]E4once
+ __ZZ46+[VCPPreAnalyzer _enableSceneAssetConcurrency]E6enable
+ __ZZ46+[VCPSettlingEffectAnalyzer getFRCQualityMode]E10once_token
+ __ZZ46+[VCPSettlingEffectAnalyzer getFRCQualityMode]E4mode
+ __ZZ46+[VCPVideoKeyFrame isLivePhotoKeyFrameEnabled]E26isLivePhotoKeyFrameEnabled
+ __ZZ46+[VCPVideoKeyFrame isLivePhotoKeyFrameEnabled]E4once
+ __ZZ47+[VCPFreeFormSearch getHighSimilarityThreshold]E4once
+ __ZZ47+[VCPFreeFormSearch getMaxSimilarityDiffFor1UP]E17maxSimilarityDiff
+ __ZZ47+[VCPFreeFormSearch getMaxSimilarityDiffFor1UP]E4once
+ __ZZ47+[VCPFreeFormSearch getMinSimilarityHighRecall]E4once
+ __ZZ47+[VCPMediaAnalyzer _getDistanceDescriptorClass]E4once
+ __ZZ48+[VCPHandGestureMitigator getFaceExtensionRatio]E4once
+ __ZZ48+[VCPHandGestureMitigator getFaceExtensionRatio]E5ratio
+ __ZZ48+[VCPPhotosAutoCounterWorker _dumpAssetsToFaces]E4dump
+ __ZZ48+[VCPPhotosAutoCounterWorker _dumpAssetsToFaces]E4once
+ __ZZ49+[MADChangeRequest(Asset) _isLegacyResultEnabled]E4once
+ __ZZ50+[VCPFaceAnalyzer _downsampleBeforeFaceProcessing]E10downsample
+ __ZZ50+[VCPFaceAnalyzer _downsampleBeforeFaceProcessing]E4once
+ __ZZ50+[VCPHandGestureMitigator getMinTiltingThumbAngle]E4once
+ __ZZ50+[VCPHandGestureMitigator getMinTiltingThumbAngle]E8minAngle
+ __ZZ50+[VCPImageFaceDetector isLivePhotoKeyFrameEnabled]E26isLivePhotoKeyFrameEnabled
+ __ZZ50+[VCPImageFaceDetector isLivePhotoKeyFrameEnabled]E4once
+ __ZZ50+[VCPImageHandsAnalyzer getInsetForRejectingHands]E4once
+ __ZZ50+[VCPImageHandsAnalyzer getInsetForRejectingHands]E5inset
+ __ZZ50+[VCPMovieAnalyzer isHeuristicStickerScoreEnabled]E30isHeuristicStickerScoreEnabled
+ __ZZ50+[VCPMovieAnalyzer isHeuristicStickerScoreEnabled]E4once
+ __ZZ52+[VCPFullVideoAnalyzer useSceneprintInSceneAnalysis]E3use
+ __ZZ52+[VCPFullVideoAnalyzer useSceneprintInSceneAnalysis]E4once
+ __ZZ53+[MADEmbeddingStore includeAudioFusedVideoEmbeddings]E4once
+ __ZZ53+[MADEmbeddingStore includeAudioFusedVideoEmbeddings]E7include
+ __ZZ53+[VCPMovieHighlightAnalyzer getMinimumHighlightInSec]E4once
+ __ZZ53+[VCPMovieHighlightAnalyzer getMinimumHighlightInSec]E6length
+ __ZZ54+[PHPhotoLibrary(MediaAnalysis) mad_clusterVideoFaces]E17clusterVideoFaces
+ __ZZ54+[PHPhotoLibrary(MediaAnalysis) mad_clusterVideoFaces]E4once
+ __ZZ54+[VCPHandGestureMitigator getPalmScaleChangeThreshold]E4once
+ __ZZ54+[VCPHandGestureMitigator getPalmScaleChangeThreshold]E5ratio
+ __ZZ54+[VCPImageCaptionAnalyzer writeSpatialEmbeddingToFile]E4once
+ __ZZ54+[VCPImageCaptionAnalyzer writeSpatialEmbeddingToFile]E7enabled
+ __ZZ54+[VCPSettlingEffectAnalyzer disableVideoQualityGating]E4once
+ __ZZ54+[VCPSettlingEffectAnalyzer disableVideoQualityGating]E8disabled
+ __ZZ54+[VCPVideoKeyFrameAnalyzer isLivePhotoKeyFrameEnabled]E26isLivePhotoKeyFrameEnabled
+ __ZZ54+[VCPVideoKeyFrameAnalyzer isLivePhotoKeyFrameEnabled]E4once
+ __ZZ54+[VCPVideoThumbnailAnalyzer getMaxNumThumbnailsPerMin]E4once
+ __ZZ54+[VCPVideoThumbnailAnalyzer getMaxNumThumbnailsPerMin]E6maxNum
+ __ZZ55+[VCPFaceAnalyzer _forwardCompatibleFaceSigmaThreshold]E4once
+ __ZZ55+[VCPFaceAnalyzer _forwardCompatibleFaceSigmaThreshold]E9threshold
+ __ZZ55+[VCPHandGestureMitigator getPalmMoveDistanceThreshold]E4once
+ __ZZ55+[VCPHandGestureMitigator getPalmMoveDistanceThreshold]E5ratio
+ __ZZ56+[VCPFaceAnalyzer _forwardCompatibleTorsoSigmaThreshold]E4once
+ __ZZ56+[VCPFaceAnalyzer _forwardCompatibleTorsoSigmaThreshold]E9threshold
+ __ZZ56+[VCPHandGestureMitigator getHandMotionLookBackDuration]E4once
+ __ZZ56+[VCPHandGestureMitigator getHandMotionLookBackDuration]E5ratio
+ __ZZ56+[VCPSettlingEffectAnalyzer disableBurstFrameDropGating]E4once
+ __ZZ56+[VCPSettlingEffectAnalyzer disableBurstFrameDropGating]E8disabled
+ __ZZ57+[VCPSettlingEffectAnalyzer disableStillTransitionGating]E4once
+ __ZZ57+[VCPSettlingEffectAnalyzer disableStillTransitionGating]E8disabled
+ __ZZ57+[VCPVideoCNNAnalyzer isMLSettlingEffectPregatingEnabled]E4once
+ __ZZ57+[VCPVideoCNNAnalyzer isMLSettlingEffectPregatingEnabled]E6enable
+ __ZZ58+[PHPhotoLibrary(MediaAnalysis) mad_isInitialAnalysisPass]E21isInitialAnalysisPass
+ __ZZ58+[PHPhotoLibrary(MediaAnalysis) mad_isInitialAnalysisPass]E4once
+ __ZZ58+[VCPImageCaptionAnalyzer useVCPMobileAssetAXCaptionModel]E4once
+ __ZZ58+[VCPImageCaptionAnalyzer useVCPMobileAssetAXCaptionModel]E7enabled
+ __ZZ58+[VCPSettlingEffectAnalyzer disableMetadataIntegrityCheck]E4once
+ __ZZ58+[VCPSettlingEffectAnalyzer disableMetadataIntegrityCheck]E8disabled
+ __ZZ59+[VCPMovieHighlightAnalyzer isHeuristicStickerScoreEnabled]E30isHeuristicStickerScoreEnabled
+ __ZZ59+[VCPMovieHighlightAnalyzer isHeuristicStickerScoreEnabled]E4once
+ __ZZ59+[VCPVideoAnalysisPipelineManager shouldUseGraphProcessing]E24shouldUseGraphProcessing
+ __ZZ59+[VCPVideoAnalysisPipelineManager shouldUseGraphProcessing]E4once
+ __ZZ60+[VCPMovieCurationAnalyzer isSettlingEffectPregatingEnabled]E4once
+ __ZZ60+[VCPMovieCurationAnalyzer isSettlingEffectPregatingEnabled]E6enable
+ __ZZ60-[VCPMADImageSafetyClassificationTask logMemoryWithMessage:]E4once
+ __ZZ60-[VCPMADImageSafetyClassificationTask logMemoryWithMessage:]E7enabled
+ __ZZ61+[PHAsset(MediaAnalysisOCRProcessing) vcp_ocrGatingThreshold]E4once
+ __ZZ61+[PHAsset(MediaAnalysisOCRProcessing) vcp_ocrGatingThreshold]E9threshold
+ __ZZ62+[PHAsset(MediaAnalysisComputeSync) mad_isComputeSyncDisabled]E10isDisabled
+ __ZZ62+[PHAsset(MediaAnalysisComputeSync) mad_isComputeSyncDisabled]E4once
+ __ZZ62+[VCPPhotosSceneprintAssetProcessingTask _panoVNRequestMethod]E4once
+ __ZZ62+[VCPPhotosSceneprintAssetProcessingTask _panoVNRequestMethod]E6method
+ __ZZ64+[PHAssetResource(MediaAnalysis) mad_disableComputeSyncDownload]E4once
+ __ZZ64+[PHAssetResource(MediaAnalysis) mad_disableComputeSyncDownload]E8disabled
+ __ZZ64+[VCPMovieHighlightAnalyzer isEnhancementByTranscriptionEnabled]E4once
+ __ZZ64+[VCPMovieHighlightAnalyzer isEnhancementByTranscriptionEnabled]E6enable
+ __ZZ66+[PHAsset(MediaAnalysisVisualSearchProcessing) enableStickerScore]E4once
+ __ZZ66+[PHAsset(MediaAnalysisVisualSearchProcessing) enableStickerScore]E6enable
+ __ZZ67-[PHPhotoLibrary(MediaAnalysis) mad_pauseFCPeopleFurtherProcessing]E4once
+ __ZZ67-[PHPhotoLibrary(MediaAnalysis) mad_pauseFCPeopleFurtherProcessing]E5pause
+ __ZZ68+[VCPHandGestureMitigator getGestureTypeConsistencyLookBackDuration]E4once
+ __ZZ68+[VCPHandGestureMitigator getGestureTypeConsistencyLookBackDuration]E8duration
+ __ZZ68+[VCPPhotosQuickFaceIdentificationManager _fastFaceMigrationEnabled]E4once
+ __ZZ68+[VCPPhotosQuickFaceIdentificationManager _fastFaceMigrationEnabled]E7enabled
+ __ZZ69+[VCPFullAnalysisAssetProcessingTask AllowPersistSettlingEffectScore]E4once
+ __ZZ74-[PHAsset(MediaAnalysisComputeSync) mad_isEligibleForComputeSyncIngestion]E4once
+ __ZZ89+[VCPPhotosFace _isColocatingAnimalObservation:withFaceObservations:orTorsoObservations:]E12iouThreshold
+ __ZZ89+[VCPPhotosFace _isColocatingAnimalObservation:withFaceObservations:orTorsoObservations:]E4once
+ ___100-[VCPMediaAnalysisService submitPhotosTUFastPassProcessingForPhotoLibraryURL:withCompletionHandler:]_block_invoke
+ ___100-[VCPMediaAnalysisService submitPhotosTUFastPassProcessingForPhotoLibraryURL:withCompletionHandler:]_block_invoke_2
+ ___102-[VCPMediaAnalysisService submitPhotosFaceFastPassProcessingForPhotoLibraryURL:withCompletionHandler:]_block_invoke
+ ___102-[VCPMediaAnalysisService submitPhotosFaceFastPassProcessingForPhotoLibraryURL:withCompletionHandler:]_block_invoke_2
+ ___103+[VCPAnalysisProgressQuery reportProgressForPhotoLibrary:taskID:logMessage:cancelOrExtendTimeoutBlock:]_block_invoke
+ ___103-[VCPMediaAnalysisService submitPhotosSceneFastPassProcessingForPhotoLibraryURL:withCompletionHandler:]_block_invoke
+ ___103-[VCPMediaAnalysisService submitPhotosSceneFastPassProcessingForPhotoLibraryURL:withCompletionHandler:]_block_invoke_2
+ ___112-[MADPersonalizedEmbeddingTask processSegments:resource:keyImageSegment:personalizationIndex:textEncoderInputs:]_block_invoke
+ ___160-[VCPHomeKitAnalysisSession requestGenerativeProcessingWithClipID:previousAnalysis:fragmentTimeRange:embeddingOnly:clientPrompt:clientLocale:completionHandler:]_block_invoke
+ ___160-[VCPHomeKitAnalysisSession requestGenerativeProcessingWithClipID:previousAnalysis:fragmentTimeRange:embeddingOnly:clientPrompt:clientLocale:completionHandler:]_block_invoke_2
+ ___160-[VCPHomeKitAnalysisSession requestGenerativeProcessingWithClipID:previousAnalysis:fragmentTimeRange:embeddingOnly:clientPrompt:clientLocale:completionHandler:]_block_invoke_3
+ ___166-[MADPersonalizedEmbeddingTask processGenerativePlaygroundsOutput:resource:imageSegment:personalizationIndex:embeddingResult:hiddenLayerResult:pooledEmbeddingResult:]_block_invoke
+ ___203-[VCPHomeKitAnalysisSession processWithVideoFragments:previousAnalysis:captionFrameCount:embeddingOnly:clientPrompt:clientLocale:faceMetadata:captionOverride:decodeTargetMaxResolution:completionHandler:]_block_invoke
+ ___203-[VCPHomeKitAnalysisSession processWithVideoFragments:previousAnalysis:captionFrameCount:embeddingOnly:clientPrompt:clientLocale:faceMetadata:captionOverride:decodeTargetMaxResolution:completionHandler:]_block_invoke_2
+ ___26+[VCPFaceMerger _allowANE]_block_invoke
+ ___27+[VCPPreAnalyzer _allowANE]_block_invoke
+ ___27+[VCPPreAnalyzer _useR14J9]_block_invoke
+ ___28+[VCPPreAnalyzer _includeCN]_block_invoke
+ ___28+[VCPPreAnalyzer _includeDO]_block_invoke
+ ___28+[VCPPreAnalyzer _includeGV]_block_invoke
+ ___28+[VCPPreAnalyzer _includeLM]_block_invoke
+ ___28+[VCPPreAnalyzer _includePA]_block_invoke
+ ___28+[VCPPreAnalyzer _includeSE]_block_invoke
+ ___28+[VCPPreAnalyzer _includeSO]_block_invoke
+ ___28+[VCPPreAnalyzer _includeWP]_block_invoke
+ ___29+[VCPPreAnalyzer _includeDMF]_block_invoke
+ ___29+[VCPPreAnalyzer _includeIVS]_block_invoke
+ ___29+[VCPPreAnalyzer _includeSDG]_block_invoke
+ ___30+[VCPPreAnalyzer _includeMeme]_block_invoke
+ ___30+[VCPPreAnalyzer _includeNSFW]_block_invoke
+ ___31+[VCPFaceCropManager _allowANE]_block_invoke
+ ___32+[VCPPreAnalyzer _getSHRevision]_block_invoke
+ ___33+[VCPImageManager loggingEnabled]_block_invoke
+ ___33+[VCPVideoInterpolator isEnabled]_block_invoke
+ ___34+[VCPPreAnalyzer _includeDocument]_block_invoke
+ ___34+[VCPPreAnalyzer _includeRotation]_block_invoke
+ ___35+[VCPPreAnalysisRequests includeCN]_block_invoke
+ ___35+[VCPPreAnalysisRequests includeDO]_block_invoke
+ ___35+[VCPPreAnalysisRequests includeGV]_block_invoke
+ ___35+[VCPPreAnalysisRequests includeLM]_block_invoke
+ ___35+[VCPPreAnalysisRequests includePA]_block_invoke
+ ___35+[VCPPreAnalysisRequests includeSE]_block_invoke
+ ___35+[VCPPreAnalysisRequests includeSO]_block_invoke
+ ___35+[VCPPreAnalysisRequests includeWP]_block_invoke
+ ___36+[PHAsset(VCPPHFaces) vcp_usePHFace]_block_invoke
+ ___36+[VCPFullVideoAnalyzer enableMoflow]_block_invoke
+ ___36+[VCPPreAnalysisRequests includeDMF]_block_invoke
+ ___36+[VCPPreAnalysisRequests includeIVS]_block_invoke
+ ___36+[VCPPreAnalysisRequests includeSDG]_block_invoke
+ ___36+[VCPVideoSceneClassifier _allowANE]_block_invoke
+ ___37+[VCPEffectsAnalyzer usePHAssetScene]_block_invoke
+ ___37+[VCPFaceAnalyzer _faceprintFastMode]_block_invoke
+ ___37+[VCPFreeFormSearch getMinSimilarity]_block_invoke
+ ___37+[VCPFreeFormSearch getSearchTesting]_block_invoke
+ ___37+[VCPPreAnalysisRequests includeJunk]_block_invoke
+ ___37+[VCPPreAnalysisRequests includeMeme]_block_invoke
+ ___37+[VCPPreAnalysisRequests includeNSFW]_block_invoke
+ ___38+[VCPHandGestureClassifier enableFlip]_block_invoke
+ ___39+[VCPImageHandsAnalyzer getExtendRatio]_block_invoke
+ ___39+[VCPImageManager _exportReencodedJPEG]_block_invoke
+ ___39+[VCPRequest useHandsLitePoseForVision]_block_invoke
+ ___39+[VCPTextEncoder useCSULanguageEncoder]_block_invoke
+ ___40+[MADSharedTextEncoder textEncoderLimit]_block_invoke
+ ___40+[VCPFaceIDModel newMutablePersonsModel]_block_invoke
+ ___41+[VCPMovieAnalyzer persistAudioEmbedding]_block_invoke
+ ___41+[VCPPreAnalysisRequests includeDocument]_block_invoke
+ ___41+[VCPPreAnalysisRequests includeRotation]_block_invoke
+ ___41+[VCPSceneprintDescriptor usePHAssetData]_block_invoke
+ ___41+[VCPVideoInterpolator getFRCQualityMode]_block_invoke
+ ___42+[PHAsset(VCPPHFaces) mad_peopleThreshold]_block_invoke
+ ___42+[VCPImageHumanPoseAnalyzer saveKeypoints]_block_invoke
+ ___42+[VCPMADMLScalingTask getDownsamplingMode]_block_invoke
+ ___42+[VCPMovieAnalyzer enableAudioVideoFusion]_block_invoke
+ ___42+[VCPVideoCNNAnalyzer adaptiveSegmentType]_block_invoke
+ ___42+[VCPVideoCNNAnalyzer isMUBackboneEnabled]_block_invoke
+ ___43+[VCPAnalysisProgressQuery _screenProgress]_block_invoke
+ ___43+[VCPMovieAnalyzer shouldProcessAudioAsync]_block_invoke
+ ___43+[VCPPreAnalysisRequests sharpnessRevision]_block_invoke
+ ___43+[VCPVideoCNNAnalyzer forcePersonDetection]_block_invoke
+ ___43+[VCPVideoCNNAnalyzer isMLHighlightEnabled]_block_invoke
+ ___44+[VCPFaceIDModel petClassificationThreshold]_block_invoke
+ ___44+[VCPMediaAnalyzer includeTorsoOnlyForOneUP]_block_invoke
+ ___44+[VCPMobileAssetManager isCaptionOTAEnabled]_block_invoke
+ ___44+[VCPMovieAnalyzer MaxNumThumbnailsPerVideo]_block_invoke
+ ___44+[VCPMovieAnalyzer getMaximumHighlightInSec]_block_invoke
+ ___44+[VCPPhotosAutoCounterWorker _dumpFaceprint]_block_invoke
+ ___44+[VCPVideoInterpolator allowMultipleFormats]_block_invoke
+ ___44+[VCPVideoInterpolator processTextureStyles]_block_invoke
+ ___45+[VCPFaceAnalyzer _smallFaceWarningThreshold]_block_invoke
+ ___45+[VCPHandGestureMitigator getMinTiltingAngle]_block_invoke
+ ___45+[VCPMobileAssetManager isOTAFailTestEnabled]_block_invoke
+ ___45+[VCPMovieAnalyzer getEnableMovieHumanAction]_block_invoke
+ ___45+[VCPVideoInterpolator allowDetectSingleDrop]_block_invoke
+ ___45+[VCPVideoStabilizer saveStabilizationRecipe]_block_invoke
+ ___46+[PHAsset(VCPPHFaces) vcp_usePHFaceExpression]_block_invoke
+ ___46+[VCPHandGestureMitigator getMinHandFaceRatio]_block_invoke
+ ___46+[VCPImageCaptionAnalyzer greedySearchEnabled]_block_invoke
+ ___46+[VCPPhotoAnalyzer isLivePhotoKeyFrameEnabled]_block_invoke
+ ___46+[VCPPreAnalyzer _enableSceneAssetConcurrency]_block_invoke
+ ___46+[VCPSettlingEffectAnalyzer getFRCQualityMode]_block_invoke
+ ___46+[VCPVideoKeyFrame isLivePhotoKeyFrameEnabled]_block_invoke
+ ___47+[VCPFreeFormSearch getHighSimilarityThreshold]_block_invoke
+ ___47+[VCPFreeFormSearch getMaxSimilarityDiffFor1UP]_block_invoke
+ ___47+[VCPFreeFormSearch getMinSimilarityHighRecall]_block_invoke
+ ___47+[VCPMediaAnalyzer _getDistanceDescriptorClass]_block_invoke
+ ___47+[VNImageBasedRequest(MediaAnalysis) _allowANE]_block_invoke
+ ___48+[VCPHandGestureMitigator getFaceExtensionRatio]_block_invoke
+ ___48+[VCPPhotosAutoCounterWorker _dumpAssetsToFaces]_block_invoke
+ ___48+[VNRequest(MediaAnalysis) mad_includeEntityNet]_block_invoke
+ ___49+[MADChangeRequest(Asset) _isLegacyResultEnabled]_block_invoke
+ ___50+[VCPFaceAnalyzer _downsampleBeforeFaceProcessing]_block_invoke
+ ___50+[VCPHandGestureMitigator getMinTiltingThumbAngle]_block_invoke
+ ___50+[VCPImageFaceDetector isLivePhotoKeyFrameEnabled]_block_invoke
+ ___50+[VCPImageHandsAnalyzer getInsetForRejectingHands]_block_invoke
+ ___50+[VCPMovieAnalyzer isHeuristicStickerScoreEnabled]_block_invoke
+ ___50-[MADSharedTextTokenizer tokenIDsForText:offsets:]_block_invoke
+ ___52+[VCPFullVideoAnalyzer useSceneprintInSceneAnalysis]_block_invoke
+ ___53+[MADEmbeddingStore includeAudioFusedVideoEmbeddings]_block_invoke
+ ___53+[VCPMovieHighlightAnalyzer getMinimumHighlightInSec]_block_invoke
+ ___54+[PHPhotoLibrary(MediaAnalysis) mad_clusterVideoFaces]_block_invoke
+ ___54+[VCPHandGestureMitigator getPalmScaleChangeThreshold]_block_invoke
+ ___54+[VCPImageCaptionAnalyzer writeSpatialEmbeddingToFile]_block_invoke
+ ___54+[VCPSettlingEffectAnalyzer disableVideoQualityGating]_block_invoke
+ ___54+[VCPVideoKeyFrameAnalyzer isLivePhotoKeyFrameEnabled]_block_invoke
+ ___54+[VCPVideoThumbnailAnalyzer getMaxNumThumbnailsPerMin]_block_invoke
+ ___55+[VCPFaceAnalyzer _forwardCompatibleFaceSigmaThreshold]_block_invoke
+ ___55+[VCPHandGestureMitigator getPalmMoveDistanceThreshold]_block_invoke
+ ___56+[VCPFaceAnalyzer _forwardCompatibleTorsoSigmaThreshold]_block_invoke
+ ___56+[VCPHandGestureMitigator getHandMotionLookBackDuration]_block_invoke
+ ___56+[VCPSettlingEffectAnalyzer disableBurstFrameDropGating]_block_invoke
+ ___57+[VCPSettlingEffectAnalyzer disableStillTransitionGating]_block_invoke
+ ___57+[VCPVideoCNNAnalyzer isMLSettlingEffectPregatingEnabled]_block_invoke
+ ___58+[PHPhotoLibrary(MediaAnalysis) mad_isInitialAnalysisPass]_block_invoke
+ ___58+[VCPImageCaptionAnalyzer useVCPMobileAssetAXCaptionModel]_block_invoke
+ ___58+[VCPSettlingEffectAnalyzer disableMetadataIntegrityCheck]_block_invoke
+ ___59+[VCPFaceProcessingServiceWorker _similarityScoreThreshold]_block_invoke
+ ___59+[VCPMovieHighlightAnalyzer isHeuristicStickerScoreEnabled]_block_invoke
+ ___59+[VCPVideoAnalysisPipelineManager shouldUseGraphProcessing]_block_invoke
+ ___60+[VCPMovieCurationAnalyzer isSettlingEffectPregatingEnabled]_block_invoke
+ ___60-[VCPMADImageSafetyClassificationTask logMemoryWithMessage:]_block_invoke
+ ___61+[PHAsset(MediaAnalysisOCRProcessing) vcp_ocrGatingThreshold]_block_invoke
+ ___62+[PHAsset(MediaAnalysisComputeSync) mad_isComputeSyncDisabled]_block_invoke
+ ___62+[VCPPhotosSceneprintAssetProcessingTask _panoVNRequestMethod]_block_invoke
+ ___64+[PHAssetResource(MediaAnalysis) mad_disableComputeSyncDownload]_block_invoke
+ ___64+[VCPMovieHighlightAnalyzer isEnhancementByTranscriptionEnabled]_block_invoke
+ ___66+[PHAsset(MediaAnalysisVisualSearchProcessing) enableStickerScore]_block_invoke
+ ___67-[PHPhotoLibrary(MediaAnalysis) mad_pauseFCPeopleFurtherProcessing]_block_invoke
+ ___67-[VCPHomeMaintenanceTask _runResidentMaintenanceWithResults:error:]_block_invoke
+ ___68+[VCPHandGestureMitigator getGestureTypeConsistencyLookBackDuration]_block_invoke
+ ___68+[VCPPhotosQuickFaceIdentificationManager _fastFaceMigrationEnabled]_block_invoke
+ ___69+[VCPFullAnalysisAssetProcessingTask AllowPersistSettlingEffectScore]_block_invoke
+ ___74-[PHAsset(MediaAnalysisComputeSync) mad_isEligibleForComputeSyncIngestion]_block_invoke
+ ___88-[VCPMediaAnalysisService submitDatabaseRestoreFastPassProcessingWithCompletionHandler:]_block_invoke
+ ___88-[VCPMediaAnalysisService submitDatabaseRestoreFastPassProcessingWithCompletionHandler:]_block_invoke_2
+ ___89+[VCPPhotosFace _isColocatingAnimalObservation:withFaceObservations:orTorsoObservations:]_block_invoke
+ ___VCPBaseRetryIntervalSeconds_block_invoke
+ ___VCPMADUnifiedBackgroundProcessing_block_invoke
+ ___VCPPersonFaceVIPMatchingThreshold_block_invoke
+ ___block_descriptor_105_ea8_32s40s48s56s64s72s80s88bs_e5_v8?0ls32l8s88l8s40l8s48l8s56l8s64l8s72l8s80l8
+ ___block_descriptor_129_ea8_32s40s48s56s64s72bs_e5_v8?0ls32l8s72l8s40l8s48l8s56l8s64l8
+ ___block_descriptor_32_e22_v24?0"NSString"8^B16l
+ ___block_descriptor_32_e24_v32?0"NSValue"8Q16^B24l
+ ___block_descriptor_32_e25_v32?0"NSString"8Q16^B24l
+ ___block_descriptor_32_e29_v32?0"NSDictionary"8Q16^B24l
+ ___block_descriptor_32_e36_v32?0"MADTextEncoderInput"8Q16^B24l
+ ___block_descriptor_40_ea8_32s_e36_v24?0"MADManagedPhotosResult"8^B16ls32l8
+ ___block_descriptor_48_ea8_32s40bs_e17_v16?0"NSError"8ls32l8s40l8
+ ___block_descriptor_64_ea8_32s40s48bs56bs_e5_B8?0ls32l8s40l8s48l8s56l8
+ ___block_descriptor_64_ea8_32s40s48r56r_e34_v24?0"NSDictionary"8"NSError"16ls32l8r48l8r56l8s40l8
+ ___block_descriptor_64_ea8_32s40s48r56r_e5_v8?0ls32l8s40l8r48l8r56l8
+ __allowANE.allowed
+ __allowANE.once
+ __similarityScoreThreshold.once
+ __similarityScoreThreshold.threshold
+ _dlopenHelper$PhotosIntelligence
+ _dlopenHelperFlag$PhotosIntelligence
+ _host_statistics64
+ _isCaptionOTAEnabled.isCaptionOTAEnabled
+ _isCaptionOTAEnabled.once
+ _isOTAFailTestEnabled.isOTAFailTestEnabled
+ _isOTAFailTestEnabled.once
+ _kCMITextureStylesPersonInputDataKey_faceID
+ _kCMITextureStylesPersonInputDataKey_faceROI
+ _kMinDurationInSeconds
+ _kVTCompressionPropertyKey_MaximumRealTimeFrameRate
+ _kVTProfileLevel_HEVC_Monochrome_AutoLevel
+ _mach_host_self
+ _mad_includeEntityNet.include
+ _mad_includeEntityNet.once
+ _proc_pid_rusage
+ _usePHAssetScene.once
+ _usePHAssetScene.use
+ _vm_page_size
- +[PHAssetResourceManager(MediaAnalysis) vcp_inMemoryDownload:withTaskID:toData:cancel:]
- +[VCPHomeKitAnalysisSession requestHistogramCalculationForPixelBuffer:normalizedBoundingBox:error:]
- +[VCPHomeKitAnalysisSession sessionWithProperties:andResultsHandler:]
- +[VCPMovieAssetWriter assetWriterWithURL:andTrack:andBitrate:withOutputSize:enableAudio:enableStyle:hasStyleApplied:]
- -[MADTextTokenizationTask processInput:resource:tokenIDs:error:]
- -[VCPHomeKitAnalysisSession processWithVideoAnalyzerFragmentResult:completionHandler:]
- -[VCPHomeKitAnalysisSession processWithVideoFragments:previousAnalysis:captionFrameCount:embeddingOnly:clientPrompt:clientLocale:faceMetadata:completionHandler:]
- -[VCPHomeKitAnalysisSession requestGenerativeProcessingWithClipID:previousAnalysis:fragmentSequenceRange:embeddingOnly:clientPrompt:completionHandler:]
- -[VCPHomeKitAnalysisSession requestGenerativeProcessingWithPreviousAnalysis:fragmentRange:embeddingOnly:clientPrompt:completionHandler:]
- -[VCPMADResourceManager reserveBudgetNormalized:]
- -[VCPMovieAssetWriter initWithURL:andTrack:andBitrate:withOutputSize:enableAudio:enableStyle:hasStyleApplied:]
- -[VCPVideoInterpolator deserializeMetadata:]
- -[VCPVideoInterpolator findIntraFrameList:]
- GCC_except_table265
- GCC_except_table271
- GCC_except_table282
- GCC_except_table300
- GCC_except_table309
- GCC_except_table326
- GCC_except_table327
- GCC_except_table332
- GCC_except_table336
- GCC_except_table341
- GCC_except_table344
- GCC_except_table345
- GCC_except_table353
- GCC_except_table362
- GCC_except_table371
- GCC_except_table389
- GCC_except_table398
- GCC_except_table407
- GCC_except_table416
- GCC_except_table439
- GCC_except_table445
- GCC_except_table448
- GCC_except_table449
- GCC_except_table451
- GCC_except_table454
- GCC_except_table457
- GCC_except_table460
- GCC_except_table465
- GCC_except_table466
- GCC_except_table468
- GCC_except_table477
- GCC_except_table482
- GCC_except_table485
- GCC_except_table486
- GCC_except_table488
- GCC_except_table494
- GCC_except_table497
- GCC_except_table503
- GCC_except_table504
- GCC_except_table515
- GCC_except_table517
- __ZL21FigAssetCopyTrackByIDPK14OpaqueFigAssetiPPK19OpaqueFigAssetTrack
- __ZNKSt3__110__function6__funcIZNK13sentencepiece3bpe5Model12SampleEncodeENS_17basic_string_viewIcNS_11char_traitsIcEEEEfE3$_0FvS8_PNS_6vectorINS_4pairIS8_iEENS_9allocatorISC_EEEEEE11target_typeEv
- __ZNKSt3__110__function6__funcIZNK13sentencepiece3bpe5Model12SampleEncodeENS_17basic_string_viewIcNS_11char_traitsIcEEEEfE3$_0FvS8_PNS_6vectorINS_4pairIS8_iEENS_9allocatorISC_EEEEEE6targetERKSt9type_info
- __ZNKSt3__110__function6__funcIZNK13sentencepiece3bpe5Model12SampleEncodeENS_17basic_string_viewIcNS_11char_traitsIcEEEEfE3$_0FvS8_PNS_6vectorINS_4pairIS8_iEENS_9allocatorISC_EEEEEE7__cloneEPNS0_6__baseISH_EE
- __ZNKSt3__110__function6__funcIZNK13sentencepiece3bpe5Model12SampleEncodeENS_17basic_string_viewIcNS_11char_traitsIcEEEEfE3$_0FvS8_PNS_6vectorINS_4pairIS8_iEENS_9allocatorISC_EEEEEE7__cloneEv
- __ZNKSt3__18functionIFvNS_17basic_string_viewIcNS_11char_traitsIcEEEEPNS_6vectorINS_4pairIS4_iEENS_9allocatorIS7_EEEEEEclES4_SB_
- __ZNSt3__110__function12__value_funcIFvNS_17basic_string_viewIcNS_11char_traitsIcEEEEPNS_6vectorINS_4pairIS5_iEENS_9allocatorIS8_EEEEEE4swapB9fqe220106ERSE_
- __ZNSt3__110__function12__value_funcIFvNS_17basic_string_viewIcNS_11char_traitsIcEEEEPNS_6vectorINS_4pairIS5_iEENS_9allocatorIS8_EEEEEED2B9fqe220106Ev
- __ZNSt3__110__function6__funcIZNK13sentencepiece3bpe5Model12SampleEncodeENS_17basic_string_viewIcNS_11char_traitsIcEEEEfE3$_0FvS8_PNS_6vectorINS_4pairIS8_iEENS_9allocatorISC_EEEEEE18destroy_deallocateEv
- __ZNSt3__110__function6__funcIZNK13sentencepiece3bpe5Model12SampleEncodeENS_17basic_string_viewIcNS_11char_traitsIcEEEEfE3$_0FvS8_PNS_6vectorINS_4pairIS8_iEENS_9allocatorISC_EEEEEE7destroyEv
- __ZNSt3__110__function6__funcIZNK13sentencepiece3bpe5Model12SampleEncodeENS_17basic_string_viewIcNS_11char_traitsIcEEEEfE3$_0FvS8_PNS_6vectorINS_4pairIS8_iEENS_9allocatorISC_EEEEEED0Ev
- __ZNSt3__110__function6__funcIZNK13sentencepiece3bpe5Model12SampleEncodeENS_17basic_string_viewIcNS_11char_traitsIcEEEEfE3$_0FvS8_PNS_6vectorINS_4pairIS8_iEENS_9allocatorISC_EEEEEED1Ev
- __ZNSt3__110__function6__funcIZNK13sentencepiece3bpe5Model12SampleEncodeENS_17basic_string_viewIcNS_11char_traitsIcEEEEfE3$_0FvS8_PNS_6vectorINS_4pairIS8_iEENS_9allocatorISC_EEEEEEclEOS8_OSG_
- __ZTINSt3__110__function6__baseIFvNS_17basic_string_viewIcNS_11char_traitsIcEEEEPNS_6vectorINS_4pairIS5_iEENS_9allocatorIS8_EEEEEEE
- __ZTINSt3__110__function6__funcIZNK13sentencepiece3bpe5Model12SampleEncodeENS_17basic_string_viewIcNS_11char_traitsIcEEEEfE3$_0FvS8_PNS_6vectorINS_4pairIS8_iEENS_9allocatorISC_EEEEEEE
- __ZTSNSt3__110__function6__baseIFvNS_17basic_string_viewIcNS_11char_traitsIcEEEEPNS_6vectorINS_4pairIS5_iEENS_9allocatorIS8_EEEEEEE
- __ZTSNSt3__110__function6__funcIZNK13sentencepiece3bpe5Model12SampleEncodeENS_17basic_string_viewIcNS_11char_traitsIcEEEEfE3$_0FvS8_PNS_6vectorINS_4pairIS8_iEENS_9allocatorISC_EEEEEEE
- __ZTVNSt3__110__function6__funcIZNK13sentencepiece3bpe5Model12SampleEncodeENS_17basic_string_viewIcNS_11char_traitsIcEEEEfE3$_0FvS8_PNS_6vectorINS_4pairIS8_iEENS_9allocatorISC_EEEEEEE
- ___161-[VCPHomeKitAnalysisSession processWithVideoFragments:previousAnalysis:captionFrameCount:embeddingOnly:clientPrompt:clientLocale:faceMetadata:completionHandler:]_block_invoke
- ___161-[VCPHomeKitAnalysisSession processWithVideoFragments:previousAnalysis:captionFrameCount:embeddingOnly:clientPrompt:clientLocale:faceMetadata:completionHandler:]_block_invoke_2
- ___29-[VCPHomeMaintenanceTask run]_block_invoke
- ___51-[VCPVideoAnimalDetector updateWithExistingAnimals]_block_invoke_3
- ___51-[VCPVideoFullFaceDetector updateWithExistingFaces]_block_invoke_3
- ___59-[VCPHumanPoseImageRequest processImage:withOptions:error:]_block_invoke_2
- ___59-[VCPHumanPoseImageRequest processImage:withOptions:error:]_block_invoke_3
- ___61-[MADContentClassificationAnalyzer analyzeEmbedding:results:]_block_invoke_2
- ___69+[VCPHomeKitAnalysisSession sessionWithProperties:andResultsHandler:]_block_invoke
- ___73-[VCPVideoSaliencyAnalyzer analyzeFrame:withTimestamp:andDuration:flags:]_block_invoke_3
- ___79-[VCPVideoPetsActionAnalyzer analyzeFrame:timestamp:duration:frameStats:flags:]_block_invoke_2
- ___80-[VCPVideoHumanActionAnalyzer analyzeFrame:timestamp:duration:frameStats:flags:]_block_invoke_2
- ___87+[PHAssetResourceManager(MediaAnalysis) vcp_inMemoryDownload:withTaskID:toData:cancel:]_block_invoke
- ___89-[MADVectorDatabase rebuildWithForce:cancelBlock:extendTimeoutBlock:totalEmbeddingCount:]_block_invoke_2
- ___90-[VCPVideoFullFaceDetector detectTrackFacesInFrame:withTimestamp:faces:torsos:frameStats:]_block_invoke_2
- ___91-[VCPCaptureAnalysisSession analyzePixelBuffer:withTimestamp:andDuration:properties:error:]_block_invoke_2
- ___91-[VCPCaptureAnalysisSession analyzePixelBuffer:withTimestamp:andDuration:properties:error:]_block_invoke_3
- ___block_descriptor_40_e8_32s_e16_v16?0"NSData"8ls32l8
- ___block_descriptor_40_e8_32s_e8_v16?0d8ls32l8
- ___block_descriptor_48_ea8_32s40bs_e62_v32?0"MADHKSVClip"8"MADHKSVGenerativeMetrics"16"NSError"24ls32l8s40l8
- ___block_descriptor_64_e8_32s40s_e17_v16?0"NSError"8ls32l8s40l8
- ___block_descriptor_64_ea8_32s40s48s56bs_e5_v8?0ls56l8s32l8s40l8s48l8
- ___block_descriptor_72_ea8_32s40s48r56r64r_e34_v24?0"NSDictionary"8"NSError"16ls32l8s40l8r48l8r56l8r64l8
- ___block_descriptor_93_ea8_32s40s48s56s64s72s80bs_e5_v8?0ls32l8s80l8s40l8s48l8s56l8s64l8s72l8
```
