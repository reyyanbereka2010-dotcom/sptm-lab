## EmailDaemon

> `/System/Library/PrivateFrameworks/EmailDaemon.framework/EmailDaemon`

```diff

-3901.100.1.2.14
-  __TEXT.__text: 0x29199c
-  __TEXT.__objc_methlist: 0x133f4
-  __TEXT.__const: 0x524c
-  __TEXT.__gcc_except_tab: 0x4a5ec
-  __TEXT.__cstring: 0x28fca
-  __TEXT.__oslogstring: 0x1b3bf
-  __TEXT.__dlopen_cstrs: 0x3bc
+3901.200.71.2.2
+  __TEXT.__text: 0x2999bc
+  __TEXT.__objc_methlist: 0x136b4
+  __TEXT.__const: 0x53fc
+  __TEXT.__gcc_except_tab: 0x4afc0
+  __TEXT.__cstring: 0x2989a
+  __TEXT.__oslogstring: 0x1b684
+  __TEXT.__dlopen_cstrs: 0x415
   __TEXT.__ustring: 0x26
-  __TEXT.__constg_swiftt: 0x10ec
-  __TEXT.__swift5_typeref: 0x182f
-  __TEXT.__swift5_builtin: 0x104
-  __TEXT.__swift5_reflstr: 0x10df
-  __TEXT.__swift5_fieldmd: 0x1664
-  __TEXT.__swift5_assocty: 0x248
-  __TEXT.__swift5_proto: 0x39c
-  __TEXT.__swift5_types: 0x1d8
-  __TEXT.__swift5_capture: 0x830
+  __TEXT.__swift5_typeref: 0x18a2
+  __TEXT.__constg_swiftt: 0x1128
+  __TEXT.__swift5_builtin: 0x12c
+  __TEXT.__swift5_reflstr: 0x114f
+  __TEXT.__swift5_fieldmd: 0x16b0
+  __TEXT.__swift5_assocty: 0x260
+  __TEXT.__swift5_proto: 0x3a8
+  __TEXT.__swift5_types: 0x1e0
+  __TEXT.__swift5_capture: 0x89c
   __TEXT.__swift5_protos: 0x4
   __TEXT.__swift_as_entry: 0x40
   __TEXT.__swift_as_ret: 0x48
   __TEXT.__swift_as_cont: 0x60
-  __TEXT.__swift5_mpenum: 0x10
-  __TEXT.__unwind_info: 0x11220
-  __TEXT.__eh_frame: 0x16b8
+  __TEXT.__swift5_mpenum: 0x28
+  __TEXT.__unwind_info: 0x11560
+  __TEXT.__eh_frame: 0x16f0
   __TEXT.__objc_stubs: 0x0
   __TEXT.__auth_stubs: 0x0
   __TEXT.__objc_classname: 0x0
   __TEXT.__objc_methname: 0x0
   __TEXT.__objc_methtype: 0x0
-  __DATA_CONST.__const: 0x94e0
-  __DATA_CONST.__objc_classlist: 0x9e0
+  __DATA_CONST.__const: 0x95d0
+  __DATA_CONST.__objc_classlist: 0x9f8
   __DATA_CONST.__objc_catlist: 0x58
-  __DATA_CONST.__objc_protolist: 0x430
+  __DATA_CONST.__objc_protolist: 0x450
   __DATA_CONST.__objc_imageinfo: 0x8
-  __DATA_CONST.__objc_selrefs: 0xb130
-  __DATA_CONST.__objc_protorefs: 0x128
-  __DATA_CONST.__objc_superrefs: 0x5d8
-  __DATA_CONST.__objc_arraydata: 0x6b8
-  __DATA_CONST.__got: 0x1e70
-  __AUTH_CONST.__const: 0x784b
-  __AUTH_CONST.__cfstring: 0xfce0
-  __AUTH_CONST.__objc_const: 0x22648
+  __DATA_CONST.__objc_selrefs: 0xb3a8
+  __DATA_CONST.__objc_protorefs: 0x140
+  __DATA_CONST.__objc_superrefs: 0x5f0
+  __DATA_CONST.__objc_arraydata: 0x6d8
+  __DATA_CONST.__got: 0x1ed0
+  __AUTH_CONST.__const: 0x7c58
+  __AUTH_CONST.__cfstring: 0xffa0
+  __AUTH_CONST.__objc_const: 0x229a0
   __AUTH_CONST.__objc_intobj: 0xa38
-  __AUTH_CONST.__objc_arrayobj: 0x270
+  __AUTH_CONST.__objc_arrayobj: 0x2a0
   __AUTH_CONST.__objc_dictobj: 0xa0
   __AUTH_CONST.__objc_doubleobj: 0x40
-  __AUTH_CONST.__auth_got: 0x1818
-  __AUTH_CONST.__auth_ptr: 0x8d0
-  __AUTH.__objc_data: 0xb98
-  __AUTH.__data: 0x388
-  __DATA.__objc_ivar: 0x147c
-  __DATA.__data: 0x39c0
+  __AUTH_CONST.__auth_got: 0x1828
+  __AUTH_CONST.__auth_ptr: 0x8e0
+  __DATA.__objc_ivar: 0x149c
+  __DATA.__data: 0xcf0
   __DATA.__crash_info: 0x148
-  __DATA.__bss: 0x67c0
+  __DATA.__bss: 0x67e0
   __DATA.__common: 0x8
-  __DATA_DIRTY.__objc_data: 0x5c78
-  __DATA_DIRTY.__data: 0x1b00
-  __DATA_DIRTY.__bss: 0x1b80
+  __DATA_DIRTY.__objc_data: 0x6900
+  __DATA_DIRTY.__data: 0x4bc0
+  __DATA_DIRTY.__bss: 0x1d38
   __DATA_DIRTY.__common: 0x90
   - /System/Library/Frameworks/Accounts.framework/Accounts
   - /System/Library/Frameworks/AppIntents.framework/AppIntents

   - /usr/lib/swift/libswift_Concurrency.dylib
   - /usr/lib/swift/libswiftos.dylib
   - /usr/lib/swift/libswiftsimd.dylib
-  Functions: 11571
-  Symbols:   15172
-  CStrings:  5480
+  Functions: 11707
+  Symbols:   15331
+  CStrings:  5546
 
Symbols:
+ +[EDAccountAuthentication log]
+ +[EDAccountDeletionDiagnostics _descriptionForAccount:]
+ +[EDAccountDeletionDiagnostics _isEnabled]
+ +[EDAccountDeletionDiagnostics _requestIdentifierForAccount:]
+ +[EDAccountDeletionDiagnostics log]
+ +[EDAccountDeletionDiagnostics sharedInstance]
+ +[EDDataDetectionUtilities _lastWords:inString:]
+ +[EDFoundationModelContextGenerator originalContentMessageForMessage:limitOfInReplyToAncestors:condenseEmptyLines:messagePersistence:htmlStringFromMessage:error:]
+ +[EDListUnsubscribeDetector _validateHeaders:dkimVerified:]
+ +[EDListUnsubscribeDetector receivingAccountFromMessage:]
+ +[EDListUnsubscribeDetector unsubscribeTypeForHeader:]
+ +[EDListUnsubscribeDetector validatedUnsubscribeTypeForHeader:dkimVerified:]
+ +[EDMessageAuthenticator _isTemporaryDKIMError:]
+ +[EDMessageAuthenticator _mostAlignedDKIMServerStatementFromAuthenticationResult:forSender:]
+ +[EDMessageAuthenticator _setLocalResultsOnAuthenticationState:forAuthenticationResult:]
+ +[EDMessageAuthenticator _setServerResultsAsLocalResultsOnAuthenticationState:forDKIMServerStatement:dmarcServerStatus:]
+ +[EDMessageAuthenticator _setServerResultsOnAuthenticationState:forDKIMServerStatement:dmarcServerStatus:]
+ +[EDMessageAuthenticator authenticationStateForAuthenticationResult:forMessage:fromSender:trustingServer:]
+ +[EDMessageListItemPredicates _mailboxURLSubpredicatesForPredicate:mailboxPersistence:]
+ +[EDSearchableIndexItem searchableMessageForBaseMessage:htmlContent:hasCompleteData:isEncrypted:includeEncryptedBody:]
+ -[EDAccountAuthentication .cxx_destruct]
+ -[EDAccountAuthentication _hostnamesHaveSameTopLevelDomain:deliveryAccount:]
+ -[EDAccountAuthentication _shouldAutoUpdateDeliveryAccount:forChangedReceivingAccount:]
+ -[EDAccountAuthentication _updateDeliveryAccountCredentialIfNecessaryForAccountWithAccount:]
+ -[EDAccountAuthentication _updateDeliveryAccountCredentialIfNecessaryForReceivingAccount:]
+ -[EDAccountAuthentication accountFactory]
+ -[EDAccountAuthentication initWithAccountFactory:]
+ -[EDAccountAuthentication updateDeliveryAccountCredentialIfNecessaryForAccountWithIdentifier:]
+ -[EDAccountAuthentication updateDeliveryAccountCredentialIfNecessaryForAccountWithSystemAccount:]
+ -[EDAccountDeletionDiagnostics .cxx_destruct]
+ -[EDAccountDeletionDiagnostics _init]
+ -[EDAccountDeletionDiagnostics _notificationContentForAccountDescription:deletionTime:]
+ -[EDAccountDeletionDiagnostics notificationCenter]
+ -[EDAccountDeletionDiagnostics notifyOfAccountRemovedFromIndex:]
+ -[EDAccountDeletionDiagnostics setNotificationCenter:]
+ -[EDDiagnosticInfoGatherer _copyIndexingDiagnosticsDatabaseIntoDirectoryURL:options:completionPromise:]
+ -[EDDiagnosticInfoGatherer _shouldCollectIndexingDiagnostics:]
+ -[EDInMemoryThreadQueryHandler test_drain]
+ -[EDListUnsubscribeDetector .cxx_destruct]
+ -[EDListUnsubscribeDetector _listIDString:]
+ -[EDListUnsubscribeDetector _normalizedAddress:]
+ -[EDListUnsubscribeDetector _persistentKeyForHeaders:]
+ -[EDListUnsubscribeDetector _senderString:]
+ -[EDListUnsubscribeDetector acceptCommand:]
+ -[EDListUnsubscribeDetector commandForMessage:dkimVerified:]
+ -[EDListUnsubscribeDetector commandForMessage:mailToOnly:dkimVerified:]
+ -[EDListUnsubscribeDetector ignoreCommand:]
+ -[EDListUnsubscribeDetector initWithMutableDictionary:]
+ -[EDListUnsubscribeDetector init]
+ -[EDListUnsubscribeDetector removeAllPersistedCommands]
+ -[EDListUnsubscribeDetector shouldIgnoreMessageWithHeaders:]
+ -[EDMessageChangeManager hasCompletedInitialSyncForMailboxURL:]
+ -[EDMessageCountQueryHandler test_drain]
+ -[EDMessageQueryHandler test_drain]
+ -[EDPersistenceDatabaseConnection rowIDPropertyForKey:]
+ -[EDPersistenceDatabaseConnection selectLowestUnresolvedAttachmentID]
+ -[EDPersistenceDatabaseConnection setLowestUnresolvedAttachmentID:]
+ -[EDPersistenceDatabaseConnection setRowIDProperty:forKey:]
+ -[EDPrecomputedThreadQueryHandler test_drain]
+ -[EDSearchableIndexPersistence _attachmentItemsFromAttachmentData:limit:lastVisitedAttachmentID:lowestUnresolvedAttachmentID:cancelationToken:]
+ -[EDSearchableIndexPersistence _noteLowestUnresolvedAttachmentID:]
+ -[EDSearchableIndexPersistence _rewindAttachmentScanToRetryUnresolvedAttachments]
+ -[EDSearchableIndexPersistence lowestUnresolvedAttachmentID]
+ -[EDSearchableIndexPersistence markMessagesNeedingDownloadToReindex:]
+ -[EDSearchableIndexPersistence recordMessagesNeedToBeDonated:indexingType:trigger:]
+ -[EDSearchableIndexPersistence setLowestUnresolvedAttachmentID:]
+ -[EDThreadMigrator test_drain]
+ -[EDThreadScopeManager test_drain]
+ -[EDVIPManager test_drain]
+ -[_EDUnsubscribeInfo .cxx_destruct]
+ -[_EDUnsubscribeInfo initWithHeaders:]
+ -[_EDUnsubscribeInfo setMailtoURL:]
+ -[_EDUnsubscribeInfo setPostContent:]
+ -[_EDUnsubscribeInfo setPostURL:]
+ _ECMessageHeaderKeyListID
+ _ECMessageHeaderKeyListUnsubscribe
+ _ECMessageHeaderKeyListUnsubscribePost
+ _EDBiomeSignalDonationQueue.onceToken
+ _EDBiomeSignalDonationQueue.queue
+ _EDIndexableItemIndexingTypeIsUpdate
+ _EDIndexableItemIndexingTypeIsUserInitiated
+ _EDOneTimeCodeVisibleCharacterSet.onceToken
+ _EDOneTimeCodeVisibleCharacterSet.visibleCharacterSet
+ _EDSearchableIndexTransactionItemsNeedDownloadToReindex
+ _OBJC_CLASS_$_ACAccountCredential
+ _OBJC_CLASS_$_EAEmailAddressParser
+ _OBJC_CLASS_$_EDAccountAuthentication
+ _OBJC_CLASS_$_EDAccountDeletionDiagnostics
+ _OBJC_CLASS_$_EDListUnsubscribeDetector
+ _OBJC_CLASS_$_EMListUnsubscribeCommand
+ _OBJC_CLASS_$_EMMailToURLComponents
+ _OBJC_CLASS_$_MSRadarURLBuilder
+ _OBJC_CLASS_$_NSRegularExpression
+ _OBJC_CLASS_$__EDUnsubscribeInfo
+ _OBJC_IVAR_$_EDAccountAuthentication._accountFactory
+ _OBJC_IVAR_$_EDAccountDeletionDiagnostics._notificationCenter
+ _OBJC_IVAR_$_EDListUnsubscribeDetector._persistentDictionary
+ _OBJC_IVAR_$_EDSearchableIndexPersistence._lastAttachmentScanRewindDate
+ _OBJC_IVAR_$_EDSearchableIndexPersistence._lowestUnresolvedAttachmentID
+ _OBJC_IVAR_$_EDSearchableIndexPersistence._lowestUnresolvedAttachmentIDLock
+ _OBJC_IVAR_$__EDUnsubscribeInfo._mailtoURL
+ _OBJC_IVAR_$__EDUnsubscribeInfo._postContent
+ _OBJC_IVAR_$__EDUnsubscribeInfo._postURL
+ _OBJC_METACLASS_$_EDAccountAuthentication
+ _OBJC_METACLASS_$_EDAccountDeletionDiagnostics
+ _OBJC_METACLASS_$_EDListUnsubscribeDetector
+ _OBJC_METACLASS_$__EDUnsubscribeInfo
+ _UserNotificationsLibrary
+ _UserNotificationsLibraryCore.frameworkLibrary
+ __OBJC_$_CLASS_METHODS_EDAccountAuthentication
+ __OBJC_$_CLASS_METHODS_EDAccountDeletionDiagnostics
+ __OBJC_$_CLASS_METHODS_EDListUnsubscribeDetector
+ __OBJC_$_CLASS_PROP_LIST_EDAccountDeletionDiagnostics
+ __OBJC_$_INSTANCE_METHODS_EDAccountAuthentication
+ __OBJC_$_INSTANCE_METHODS_EDAccountDeletionDiagnostics
+ __OBJC_$_INSTANCE_METHODS_EDListUnsubscribeDetector
+ __OBJC_$_INSTANCE_METHODS_EDMessageChangeManager(Swift)
+ __OBJC_$_INSTANCE_METHODS__EDUnsubscribeInfo
+ __OBJC_$_INSTANCE_VARIABLES_EDAccountAuthentication
+ __OBJC_$_INSTANCE_VARIABLES_EDAccountDeletionDiagnostics
+ __OBJC_$_INSTANCE_VARIABLES_EDListUnsubscribeDetector
+ __OBJC_$_INSTANCE_VARIABLES__EDUnsubscribeInfo
+ __OBJC_$_PROP_LIST_EDAccountAuthentication
+ __OBJC_$_PROP_LIST_EDAccountDeletionDiagnostics
+ __OBJC_$_PROP_LIST_EDServerSyncedMessage
+ __OBJC_$_PROTOCOL_INSTANCE_METHODS_EDServerSyncedMessage
+ __OBJC_$_PROTOCOL_METHOD_TYPES_EDServerSyncedMessage
+ __OBJC_$_PROTOCOL_REFS_EDServerSyncedMessage
+ __OBJC_CLASS_PROTOCOLS_$_EDAccountDeletionDiagnostics
+ __OBJC_CLASS_RO_$_EDAccountAuthentication
+ __OBJC_CLASS_RO_$_EDAccountDeletionDiagnostics
+ __OBJC_CLASS_RO_$_EDListUnsubscribeDetector
+ __OBJC_CLASS_RO_$__EDUnsubscribeInfo
+ __OBJC_LABEL_PROTOCOL_$_EDServerSyncedMessage
+ __OBJC_METACLASS_RO_$_EDAccountAuthentication
+ __OBJC_METACLASS_RO_$_EDAccountDeletionDiagnostics
+ __OBJC_METACLASS_RO_$_EDListUnsubscribeDetector
+ __OBJC_METACLASS_RO_$__EDUnsubscribeInfo
+ __OBJC_PROTOCOL_$_EDServerSyncedMessage
+ ___103-[EDDiagnosticInfoGatherer _copyIndexingDiagnosticsDatabaseIntoDirectoryURL:options:completionPromise:]_block_invoke
+ ___143-[EDSearchableIndexPersistence _attachmentItemsFromAttachmentData:limit:lastVisitedAttachmentID:lowestUnresolvedAttachmentID:cancelationToken:]_block_invoke
+ ___143-[EDSearchableIndexPersistence _attachmentItemsFromAttachmentData:limit:lastVisitedAttachmentID:lowestUnresolvedAttachmentID:cancelationToken:]_block_invoke_2
+ ___143-[EDSearchableIndexPersistence _attachmentItemsFromAttachmentData:limit:lastVisitedAttachmentID:lowestUnresolvedAttachmentID:cancelationToken:]_block_invoke_3
+ ___143-[EDSearchableIndexPersistence _attachmentItemsFromAttachmentData:limit:lastVisitedAttachmentID:lowestUnresolvedAttachmentID:cancelationToken:]_block_invoke_4
+ ___162+[EDFoundationModelContextGenerator originalContentMessageForMessage:limitOfInReplyToAncestors:condenseEmptyLines:messagePersistence:htmlStringFromMessage:error:]_block_invoke
+ ___26-[EDVIPManager test_drain]_block_invoke
+ ___26-[EDVIPManager test_drain]_block_invoke_2
+ ___30+[EDAccountAuthentication log]_block_invoke
+ ___30-[EDThreadMigrator test_drain]_block_invoke
+ ___34-[EDThreadScopeManager test_drain]_block_invoke
+ ___35+[EDAccountDeletionDiagnostics log]_block_invoke
+ ___35-[EDMessageQueryHandler test_drain]_block_invoke
+ ___40-[EDMessageCountQueryHandler test_drain]_block_invoke
+ ___42-[EDInMemoryThreadQueryHandler test_drain]_block_invoke
+ ___45-[EDPrecomputedThreadQueryHandler test_drain]_block_invoke
+ ___45-[EDPrecomputedThreadQueryHandler test_drain]_block_invoke_2
+ ___46+[EDAccountDeletionDiagnostics sharedInstance]_block_invoke
+ ___48+[EDDataDetectionUtilities _lastWords:inString:]_block_invoke
+ ___60-[EDSearchableIndexPersistence lowestUnresolvedAttachmentID]_block_invoke
+ ___64-[EDAccountDeletionDiagnostics notifyOfAccountRemovedFromIndex:]_block_invoke
+ ___64-[EDSearchableIndexPersistence setLowestUnresolvedAttachmentID:]_block_invoke
+ ___69-[EDSearchableIndexPersistence markMessagesNeedingDownloadToReindex:]_block_invoke
+ ___69-[EDSearchableIndexPersistence markMessagesNeedingDownloadToReindex:]_block_invoke_2
+ ___71-[EDListUnsubscribeDetector commandForMessage:mailToOnly:dkimVerified:]_block_invoke
+ ___83-[EDSearchableIndexPersistence recordMessagesNeedToBeDonated:indexingType:trigger:]_block_invoke
+ ___83-[EDSearchableIndexPersistence recordMessagesNeedToBeDonated:indexingType:trigger:]_block_invoke_2
+ ___85-[EDPersistenceDatabaseConnection(EDSearchableIndexPersistence) rowIDPropertyForKey:]_block_invoke
+ ___87+[EDMessageListItemPredicates _mailboxURLSubpredicatesForPredicate:mailboxPersistence:]_block_invoke
+ ___87+[EDMessageListItemPredicates _mailboxURLSubpredicatesForPredicate:mailboxPersistence:]_block_invoke_2
+ ___87-[EDAccountDeletionDiagnostics _notificationContentForAccountDescription:deletionTime:]_block_invoke
+ ___93-[EDSearchableIndexPersistence _messagesRequiringIndexingForType:excludingIdentifiers:limit:]_block_invoke
+ ___EDBiomeSignalDonationQueue_block_invoke
+ ___EDOneTimeCodeVisibleCharacterSet_block_invoke
+ ___UserNotificationsLibraryCore_block_invoke
+ ___block_descriptor_40_ea8_32bs_e21_"NSPredicate"16?08ls32l8
+ ___block_descriptor_40_ea8_32s_e21_"NSPredicate"16?08ls32l8
+ ___block_descriptor_48_ea8_32s40s_e27_v16?0"MSRadarURLBuilder"8ls32l8s40l8
+ ___block_descriptor_48_ea8_32s_e52_v56?0"NSString"8{_NSRange=QQ}16{_NSRange=QQ}32^B48ls32l8
+ ___block_descriptor_48_ea8_32s_e9_16?0^8ls32l8
+ ___block_descriptor_72_ea8_32s40s48s56s64r_e53_v20?0"EDSearchableIndexAttachmentItemMetadatum"8B16ls32l8s40l8s48l8r64l8s56l8
+ ___block_descriptor_72_ea8_32s40s48s_e14_"NSArray"8?0ls32l8s40l8s48l8
+ ___block_descriptor_88_ea8_32s40s48s56s64r_e41_B16?0"EDPersistenceDatabaseConnection"8ls32l8r64l8s40l8s48l8s56l8
+ ___getUNMutableNotificationContentClass_block_invoke
+ ___getUNNotificationRequestClass_block_invoke
+ ___getUNTimeIntervalNotificationTriggerClass_block_invoke
+ ___getUNUserNotificationCenterClass_block_invoke
+ _associated conformance 17IndexingAnalytics9ItemEventO13UpdateTriggerOSHAASQ
+ _associated conformance 17IndexingAnalytics9ItemEventO13UpdateTriggerOs12CaseIterableAA8AllCasessAFP_Sl
+ _audit_stringUserNotifications
+ _flat unique So21EDServerSyncedMessage_p
+ _getUNMutableNotificationContentClass.softClass
+ _getUNNotificationRequestClass.softClass
+ _getUNTimeIntervalNotificationTriggerClass.softClass
+ _getUNUserNotificationCenterClass.softClass
+ _sharedInstance.sharedInstance
+ _swift_dynamicCastObjCProtocolConditional
+ _symbolic Say_____G 17IndexingAnalytics9ItemEventO13UpdateTriggerO
+ _symbolic Say______pG So21EDServerSyncedMessageP
+ _symbolic So22EDMessageChangeManagerC
+ _symbolic _____ 17IndexingAnalytics9ItemEventO13UpdateTriggerO
+ _symbolic _____ So22EDMessageUpdateTriggerV
+ _symbolic ______p So21EDServerSyncedMessageP
- +[EDFoundationModelContextGenerator originalContentMessageForMessage:limitOfInReplyToAncestors:checkForForwardedMessages:condenseEmptyLines:messagePersistence:htmlStringFromMessage:error:]
- +[EDInteractionEventLogLegacyPersistentBitsProvider log]
- -[EDDiagnosticInfoGatherer _copyIndexingDiagnosticsDatabaseIntoDirectoryURL:completionPromise:]
- -[EDDiagnosticInfoGatherer _shouldCollectIndexingDiagnostics]
- -[EDInteractionEventLogLegacyPersistentBitsProvider _findExistingSaltError:]
- -[EDInteractionEventLogLegacyPersistentBitsProvider _oldSalt]
- -[EDInteractionEventLogLegacyPersistentBitsProvider _persistentBits]
- -[EDInteractionEventLogLegacyPersistentBitsProvider _queryKeychainError:]
- -[EDMessageAuthenticator _isTemporaryDKIMError:]
- -[EDMessageAuthenticator _messageAuthenticationStateForAuthenticationResult:sender:trustingServer:]
- -[EDMessageAuthenticator _mostAlignedDKIMServerStatementFromAuthenticationResult:forSender:]
- -[EDSearchableIndexAttachmentItem attributeSetForFilePromise]
- -[EDSearchableIndexAttachmentItem setAttributeSetForFilePromise:]
- -[EDSearchableIndexPersistence _attachmentItemsFromAttachmentData:limit:cancelationToken:]
- -[EDSearchableIndexPersistence recordMessagesNeedToBeDonated:indexingType:]
- _OBJC_CLASS_$_EDInteractionEventLogLegacyPersistentBitsProvider
- _OBJC_CLASS_$_EMListUnsubscribeDetector
- _OBJC_IVAR_$_EDSearchableIndexAttachmentItem._attributeSetForFilePromise
- _OBJC_METACLASS_$_EDInteractionEventLogLegacyPersistentBitsProvider
- __OBJC_$_CLASS_METHODS_EDInteractionEventLogLegacyPersistentBitsProvider
- __OBJC_$_CLASS_PROP_LIST_EDInteractionEventLogLegacyPersistentBitsProvider
- __OBJC_$_INSTANCE_METHODS_EDInteractionEventLogLegacyPersistentBitsProvider
- __OBJC_$_INSTANCE_METHODS_EDMessageChangeManager
- __OBJC_$_PROP_LIST_EDInteractionEventLogLegacyPersistentBitsProvider
- __OBJC_CLASS_PROTOCOLS_$_EDInteractionEventLogLegacyPersistentBitsProvider
- __OBJC_CLASS_RO_$_EDInteractionEventLogLegacyPersistentBitsProvider
- __OBJC_METACLASS_RO_$_EDInteractionEventLogLegacyPersistentBitsProvider
- ___188+[EDFoundationModelContextGenerator originalContentMessageForMessage:limitOfInReplyToAncestors:checkForForwardedMessages:condenseEmptyLines:messagePersistence:htmlStringFromMessage:error:]_block_invoke
- ___48-[EDPrecomputedThreadQueryHandler test_tearDown]_block_invoke
- ___48-[EDPrecomputedThreadQueryHandler test_tearDown]_block_invoke_2
- ___56+[EDInteractionEventLogLegacyPersistentBitsProvider log]_block_invoke
- ___75-[EDSearchableIndexPersistence recordMessagesNeedToBeDonated:indexingType:]_block_invoke
- ___75-[EDSearchableIndexPersistence recordMessagesNeedToBeDonated:indexingType:]_block_invoke_2
- ___76-[EDInteractionEventLogLegacyPersistentBitsProvider _findExistingSaltError:]_block_invoke
- ___90-[EDSearchableIndexPersistence _attachmentItemsFromAttachmentData:limit:cancelationToken:]_block_invoke
- ___90-[EDSearchableIndexPersistence _attachmentItemsFromAttachmentData:limit:cancelationToken:]_block_invoke_2
- ___90-[EDSearchableIndexPersistence _attachmentItemsFromAttachmentData:limit:cancelationToken:]_block_invoke_3
- ___90-[EDSearchableIndexPersistence _attachmentItemsFromAttachmentData:limit:cancelationToken:]_block_invoke_4
- ___95-[EDDiagnosticInfoGatherer _copyIndexingDiagnosticsDatabaseIntoDirectoryURL:completionPromise:]_block_invoke
- ___96-[EDPersistenceDatabaseConnection(EDSearchableIndexPersistence) selectLastProcessedAttachmentID]_block_invoke
- ___block_descriptor_64_ea8_32s40s48s56s_e53_v20?0"EDSearchableIndexAttachmentItemMetadatum"8B16ls32l8s40l8s48l8s56l8
- ___block_descriptor_80_ea8_32s40s48s56s64r_e41_B16?0"EDPersistenceDatabaseConnection"8ls32l8r64l8s40l8s48l8s56l8
- ___swift_memcpy2_1
CStrings:
+ " NOT IN\n       ( "
+ "$1$2"
+ "%@,%@,%@"
+ ")\n                AS is_update,\n            "
+ "-[EDInMemoryThreadQueryHandler test_drain]"
+ "-[EDMessageChangeManager hasCompletedInitialSyncForMailboxURL:]"
+ "-[EDMessageCountQueryHandler test_drain]"
+ "-[EDMessageQueryHandler test_drain]"
+ "-[EDPrecomputedThreadQueryHandler test_drain]"
+ "-[EDSearchableIndexPersistence _attachmentItemsFromAttachmentData:limit:lastVisitedAttachmentID:lowestUnresolvedAttachmentID:cancelationToken:]"
+ "-[EDSearchableIndexPersistence lowestUnresolvedAttachmentID]"
+ "-[EDSearchableIndexPersistence markMessagesNeedingDownloadToReindex:]"
+ "-[EDSearchableIndexPersistence recordMessagesNeedToBeDonated:indexingType:trigger:]"
+ "-[EDSearchableIndexPersistence setLowestUnresolvedAttachmentID:]"
+ "-[EDThreadMigrator test_drain]"
+ "-[EDThreadScopeManager test_drain]"
+ "-[EDVIPManager test_drain]"
+ "<%{public}@> Timeout validating headers for: %@"
+ "@\"NSArray\"8@?0"
+ "@\"NSPredicate\"16@?0@8"
+ "@16@?0^@8"
+ "Account is not a receiving account. No delivery account to update: %@"
+ "Attempt to update password if needed for delivery account %@"
+ "Class getUNMutableNotificationContentClass(void)_block_invoke"
+ "Class getUNNotificationRequestClass(void)_block_invoke"
+ "Class getUNTimeIntervalNotificationTriggerClass(void)_block_invoke"
+ "Class getUNUserNotificationCenterClass(void)_block_invoke"
+ "DELETE FROM properties WHERE key = :key"
+ "EDAccountDeletionDiagnostics.m"
+ "EDListUnsubscribeDetector.m"
+ "EDThreadMigrator.m"
+ "EDThreadScopeManager.m"
+ "EmailDaemon/EDSearchableIndexAnalyticsPersistence.swift"
+ "Failed to schedule account deletion diagnostics notification: %{public}@"
+ "Ignoring server authentication results for denylisted provider for message: %{public}@"
+ "L:%@"
+ "Mail Account Deleted"
+ "Mail just removed: %@. If this wasn't intentional, tap to file a Radar. Internal Only."
+ "Mail received an account-deletion request the user did not recognize as intentional.\n\nAccount: %@\nDeletion time: %@"
+ "Marked %{public}@ messages as needing download to re-donate"
+ "Marking messages as needing download to reindex"
+ "No delivery account password found. Nothing to do"
+ "Reached the end of the attachment table, rewinding indexing cursor to %lld to retry attachments whose data was missing"
+ "Received unhandled update trigger "
+ "Receiving account password changed: %@"
+ "Resolved download policy for account %{public}s host=%s quota=%{public}s"
+ "Resolving download policy for account %{public}s with no hostname, expected an IMAP account"
+ "S:%@"
+ "SELECT COUNT(*) AS indexable_messages,       SUM(CASE WHEN messages.searchable_message IS NULL THEN 1 ELSE 0 END) AS messages_to_index,       SUM(CASE WHEN messages.searchable_message IS NOT NULL THEN 1 ELSE 0 END) AS indexed_messages,       SUM(CASE WHEN searchable_messages.message_body_indexed THEN 1 ELSE 0 END) AS message_bodies_indexed,       SUM(CASE WHEN searchable_messages.transaction_id IN (%lld, %lld) THEN 1 ELSE 0 END) AS messages_to_redonate       %@  FROM messages       LEFT OUTER JOIN searchable_messages ON messages.searchable_message = searchable_messages.ROWID WHERE deleted = '0' %@"
+ "SELECT ma.ROWID, m.ROWID, ma.mime_part_number, ma.name, m.mailbox FROM messages AS m LEFT OUTER JOIN message_attachments AS ma ON (ma.global_message_id = m.global_message_id) LEFT OUTER JOIN searchable_attachments AS s ON (ma.ROWID = s.attachment_id) WHERE ma.ROWID > %lld AND s.attachment_id IS NULL AND ma.attachment IS NOT NULL ORDER BY ma.ROWID"
+ "Scheduled account deletion diagnostics notification %{public}@"
+ "SearchableIndexDownloadPolicy"
+ "Selecting %@ property"
+ "Setting %@ property"
+ "Should not try to update delivery account password"
+ "Thinning old batches"
+ "Thinning old identified events"
+ "UNMutableNotificationContent"
+ "UNNotificationRequest"
+ "UNTimeIntervalNotificationTrigger"
+ "UNUserNotificationCenter"
+ "UPDATE OR IGNORE searchable_messages   SET transaction_id = %lld WHERE transaction_id = %lld   AND message_id IN (SELECT value FROM json_each(:message_ids)) RETURNING message_id"
+ "Unexpected Mail account deletion"
+ "Updating password for %@ did not work. Reverting password"
+ "Updating password worked for delivery account: %@"
+ "^[^<>]*<([^>]+)>\\s*$|^(.+)$"
+ "accepted"
+ "account deletion, accountsd"
+ "com.apple.mail.IMAP.newMessageLatency"
+ "com.apple.mail.biome-signal-donation"
+ "com.apple.mail.listUnsubscribeInfo"
+ "com.apple.mail.searchableIndex.lowestUnresolvedAttachmentIDKey"
+ "com.apple.mobilemail.accountDeletionDiagnostics."
+ "command"
+ "deny"
+ "ignored"
+ "mailto"
+ "message-authentication-provider-info"
+ "policy"
+ "softlink:r:path:/System/Library/Frameworks/UserNotifications.framework/UserNotifications"
+ "thinEvents(before:)"
+ "v16@?0@\"MSRadarURLBuilder\"8"
+ "v56@?0@\"NSString\"8{_NSRange=QQ}16{_NSRange=QQ}32^B48"
+ "void *UserNotificationsLibrary(void)"
+ "\xb1"
- "\n                AS is_update,\n            "
- "%@,%@"
- "-[EDSearchableIndexPersistence _attachmentItemsFromAttachmentData:limit:cancelationToken:]"
- "-[EDSearchableIndexPersistence recordMessagesNeedToBeDonated:indexingType:]"
- "<null>"
- "Error finding existing old salt: %d"
- "Failed to read old salt %{public}@"
- "Found existing old salt"
- "No old salt found"
- "Replying to forwarded message, failed to generate any original-content messages"
- "Resolved per-host policy for account %{public}s host=%{public}s quota=%{public}s"
- "SELECT COUNT(*) AS indexable_messages,       SUM(CASE WHEN messages.searchable_message IS NULL THEN 1 ELSE 0 END) AS messages_to_index,       SUM(CASE WHEN messages.searchable_message IS NOT NULL THEN 1 ELSE 0 END) AS indexed_messages,       SUM(CASE WHEN searchable_messages.message_body_indexed THEN 1 ELSE 0 END) AS message_bodies_indexed,       SUM(CASE WHEN searchable_messages.transaction_id = %lld THEN 1 ELSE 0 END) AS messages_to_redonate       %@  FROM messages       LEFT OUTER JOIN searchable_messages ON messages.searchable_message = searchable_messages.ROWID WHERE deleted = '0' %@"
- "SELECT ma.ROWID, m.ROWID, ma.mime_part_number, ma.name, m.mailbox FROM messages AS m LEFT OUTER JOIN message_attachments AS ma ON (ma.global_message_id = m.global_message_id) LEFT OUTER JOIN searchable_attachments AS s ON (ma.ROWID = s.attachment_id) WHERE ma.ROWID > %lld AND s.attachment_id IS NULL AND ma.attachment IS NOT NULL ORDER BY m.ROWID"
- "Setting latest value for lastProcessAttachmentID"
- "Warning: about to index message with an empty subject. %{public}@"
- "hasCompleteContent"
- "hasHeaders"
- "mailboxtype"
- "\x81"
```
