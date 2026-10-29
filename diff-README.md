# 27.2 (24B5089g) .vs 27.2 (24B5099f)

> **Note:** per-item pages linked from this report (`KEXTS/`, etc.) are not in this
> repository. The links were removed because they pointed at nothing; the detailed
> per-kext pages that do exist are for the 24A446 vs 24B5099f pair under
> `diff-out/27_0_1_24A446_vs_27_2_24B5099f/`, which is a different comparison.

## Inputs

- `iPhone19,2,iPhone19,3,iPhone19,7_27.2_24B5089g_Restore.ipsw`
- `iPhone19,2,iPhone19,3,iPhone19,7_27.2_24B5099f_Restore.ipsw`

## Kernel

### Version

| iOS | Version | Build | Date |
| :-- | :------ | :---- | :--- |
| 27.2 *(24B5089g)* | 27.2.0 | 13432.40.162~93 | Sun, 13Sep2026 20:22:07 PDT |
| 27.2 *(24B5099f)* | 27.2.0 | 13432.40.177.0.3~16 | Sun, 27Sep2026 21:01:09 PDT |

### Kexts

#### 🆕 NEW (1)

- `com.apple.iokit.AppleSecurityResearch`

#### ⬆️ Updated (40)

<details>
  <summary><i>View Updated</i></summary>

- com.apple.AGXG19P
- com.apple.EXBrightKext
- com.apple.driver.ASIOKit
- com.apple.driver.AppleAVD
- com.apple.driver.AppleAVE2
- com.apple.driver.AppleActuatorDriver
- com.apple.driver.AppleCS42L79Audio
- com.apple.driver.AppleCamera
- com.apple.driver.AppleConvergedIPCBBControl
- com.apple.driver.AppleDCP
- com.apple.driver.AppleDiagnosticDataAccessReadOnly
- com.apple.driver.AppleDisplayCrossbar
- com.apple.driver.AppleH16ANEInterface
- com.apple.driver.AppleHIDTransport
- com.apple.driver.AppleIDV
- com.apple.driver.AppleInputDeviceSupport
- com.apple.driver.AppleMesaSEPDriver
- com.apple.driver.AppleMobileDispH19P-DCP
- com.apple.driver.AppleMultitouchDriver
- com.apple.driver.ApplePearlSEPDriver
- com.apple.driver.ApplePhoneBTM
- com.apple.driver.AppleSEPKeyStore
- com.apple.driver.AppleSPMIPMU
- com.apple.driver.AppleSmartBatteryManagerEmbedded
- com.apple.driver.AppleT8160CLPC
- com.apple.driver.AppleiPhoneACSKPPM
- com.apple.driver.IOACIPCFamily
- com.apple.driver.IOPHaptics
- com.apple.filesystems.apfs
- com.apple.filesystems.tmpfs
- com.apple.iokit.IOBiometricFamily
- com.apple.iokit.IODisplayPortFamily
- com.apple.iokit.IOGPUFamily
- com.apple.iokit.IOMobileGraphicsFamily-DCP
- com.apple.iokit.IOReportFamily
- com.apple.kec.corecrypto
- com.apple.kernel
- com.apple.security.AKSAnalytics
- com.apple.security.AppleImage4
- com.apple.security.sandbox

</details>

## MachO

### filesystem

#### 🆕 NEW (12)

- `/System/Library/ExtensionKit/Extensions/BTAppDataMigration.appex/BTAppDataMigration`
- `/System/Library/ExtensionKit/Extensions/FileProviderSupersededAppReplacement.appex/FileProviderSupersededAppReplacement`
- `/System/Library/ExtensionKit/Extensions/KeyboardAppMigration.appex/KeyboardAppMigration`
- `/System/Library/ExtensionKit/Extensions/PerAppLanguageMigration.appex/PerAppLanguageMigration`
- `/System/Library/ExtensionKit/Extensions/PhotoLibraryInstallCoordinationExtension.appex/PhotoLibraryInstallCoordinationExtension`
- `/System/Library/ExtensionKit/Extensions/ScreenTimeAppDataMigrationExtension.appex/ScreenTimeAppDataMigrationExtension`
- `/System/Library/ExtensionKit/Extensions/ScreenTimeSettingsAppDataMigrationExtension.appex/ScreenTimeSettingsAppDataMigrationExtension`
- `/System/Library/Extensions/AppleThunderboltSAT_TS.kext/AppleThunderboltSAT_TS`
- `/System/Library/FlowTools/Tools/SiriHealthFlowTools.flowtool/SiriHealthFlowTools`
- `/System/Library/Frameworks/NetworkExtension.framework/PlugIns/NEAppReplacement.appex/NEAppReplacement`
- `/System/Library/PreferenceBundles/StoragePlugins/PassbookStoragePlugin.bundle/PassbookStoragePlugin`
- `/System/Library/Settings/SuggestedActionsSettings.settings/SuggestedActionsSettings`

#### ❌ Removed (7)

- `/System/Library/DistributedEvaluation/Plugins/PMLDESPlugin.desPlugin/PMLDESPlugin`
- `/System/Library/ExtensionKit/Extensions/FileProviderAppMigration.appex/FileProviderAppMigration`
- `/System/Library/HIDPlugins/SessionFilters/HIDSecureInputSessionFilter.plugin/HIDSecureInputSessionFilter`
- `/System/Library/Health/DiagnosticExtensionPlugins/HealthClinicalPrioritizationDiagnosticExtensionPlugin.bundle/HealthClinicalPrioritizationDiagnosticExtensionPlugin`
- `/System/Library/LocationBundles/RelevanceIntelligence.bundle/RelevanceIntelligence`
- `/System/Library/UsageBundles/PassbookUsageBundle.bundle/PassbookUsageBundle`
- `/usr/libexec/chassisplatformhostd`

#### ⬆️ Updated (1290)

- View 1290 updated files

### SystemOS

#### ⬆️ Updated (9)

- /System/Library/PrivateFrameworks/DeviceRecoveryBrainSupport.framework/DeviceRecoveryBrainSupport
- /System/Library/PrivateFrameworks/Nodes.framework/Nodes
- /System/Library/PrivateFrameworks/NodesUI.framework/NodesUI
- /System/Library/PrivateFrameworks/WeaveReplay.framework/WeaveReplay
- /System/Library/PrivateFrameworks/iCloudDriveCore.framework/Frameworks/libos-brain.dylib
- /usr/lib/libLogRedirect.dylib
- /usr/lib/libramrod.dylib
- /usr/lib/objc/libobjcMsgSend35.dylib
- /usr/libexec/Moments.framework/Moments

### AppOS

#### ⬆️ Updated (3)

- /System/Library/PreferenceBundles/MobileSafariSettings.bundle/MobileSafariSettings
- /usr/libexec/browserkitd
- /usr/libexec/safarifetcherd

### ExclaveOS

#### ⬆️ Updated (6)

- /System/ExclaveKit/System/Library/Frameworks/CodeCoverageDelegate.framework/CodeCoverageDelegate
- /System/ExclaveKit/System/Library/Frameworks/DeviceProximityDetection.framework/DeviceProximityDetection
- /System/ExclaveKit/System/Library/Frameworks/IISAudioOutputStreamClientNotifierComponent.framework/IISAudioOutputStreamClientNotifierComponent
- /System/ExclaveKit/System/Library/PrivateFrameworks/CoreAudioPolarisBridgeComponent.framework/CoreAudioPolarisBridgeComponent
- /System/ExclaveKit/usr/bin/tightbeam_stub
- /System/ExclaveKit/usr/lib/dyld

### 🔑 Entitlements

- Entitlements DIFF

## Sandbox Profiles

### Collection (21)

#### ⬆️ Updated (21)

- BackgroundShortcutRunner
- MobileSlideShow
- accessoryd
- apple-cloud-enhanced-security
- callservicesd
- com.apple.siri.ClientFlow.ClientScripter
- container
- findmydeviced
- iapd
- locationd
- maild
- medialibraryd
- mediasetupd
- morphunassetsupdaterd
- nanomapscd
- navd
- parsecd
- quicklookd
- routined
- suggestd
- tipsd

### Protobox/Autobox (240)

#### 🆕 NEW (4)

- appledepthd
- corepersonalizationd
- documentprocessingd
- rcsq_ip_SBIN

#### ⬆️ Updated (236)

<details>
  <summary><i>View Updated</i></summary>

- ACCCarPlayService
- ACCFeatureAudioProductService
- ACCHWComponentAuthService
- ANECompilerService
- ANEStorageMaintainer
- AccessibilityUIServer
- AccountsUISupportService
- AirPlaySenderService
- AppStoreService
- AppleIntelligenceReportingProcessingService
- AppleQEMUGuestAgent
- BTAvrcp
- BTMap
- BluetoothUIService
- Campo
- CarPlay
- CategoriesService
- CheckerBoard
- CircleJoinRequested
- CoreServicesUIAgent
- DPSubmissionService
- DiagnosticsSessionAvailabilityService
- DumpBasebandCrash
- EscrowSecurityAlert
- ExtensibleSSOSubscriber
- Family
- FinanceImageProcessingService
- FindMyDeviceSharedConfigurationXPCService
- FitnessIntelligenceSnapshotService
- HRTFEnrollmentService
- HomeUIService
- IMDMessageServicesAgent
- InputUI
- IntelligentRoutingDaemonLLMService
- LockScreenCamera
- ManagedAppsSubscriber
- ManagedSettingsAgent
- MessagesViewService
- MobileGestaltHelper
- NRDUpdated
- NTKFaceSnapshotService
- NetworkExtensionSubscriber
- PerfPowerServicesSignpostReader
- Photos
- ProtectedCloudKeySyncing
- PurpleReverseProxy
- RemoteManagementAgent
- ReportCrash
- SidebarFileDispatcherService
- Siri AI
- SiriHeadlessService
- SiriTTSTrainingAgent
- SoftwareUpdateUIService
- Spotlight
- SpringBoard
- StocksKitService
- SystemIntents
- ThreeBarsXPCService
- TrustMe
- UARPAssetManagerServiceMobileAsset
- UniversalControl
- UsageTrackingAgent
- UserEventAgent
- ValidUpdater
- WiFiCloudAssetsXPCService
- agentstored
- aidearlyboot
- amfid
- aned
- announced
- appleaccountd
- appleaccounttransparencyd
- appleh13camerad
- appleidsetupd
- apsd
- assetsd
- assetsubscriptiond
- assistantd
- assistivetouchd
- audioaccessoryd
- audioanalyticsd
- automationmode-writer
- avconferenced
- batteryintelligenced
- bioconvenienced
- bluetoothd
- businessservicesd
- calaccessd
- callhistoryd
- cameracaptured
- centaurid
- chronod
- ckdiscretionaryd
- cksharingmanagementd
- clipserviced
- com.apple.DeviceRecoveryBuiltinBrain
- com.apple.FTLivePhotoService
- com.apple.FontServices.FontProviderLoader
- com.apple.GeoServices.MapsOfflineServices
- com.apple.MapKit.SnapshotService
- com.apple.MessageSecurity.MSTimestampXPCService
- com.apple.MobileAsset.DownloadService.Builtin
- com.apple.NeighborhoodActivityConduitService
- com.apple.PerformanceTrace.PerformanceTraceService
- com.apple.Translate.appremoval
- com.apple.Virtualization.VirtualMachine
- com.apple.accessibility.mediaaccessibilityd
- com.apple.automation.defaultslockdownserviced
- com.apple.mobilemail.appremoval
- com.apple.news
- com.apple.photos.PCCService
- com.apple.sbd
- companionmessagesd
- configd
- conversationd
- coreduetd
- corerepaird
- corespeechd
- coresymbolicationd
- countryd
- dasd
- debugserver
- devicecheckd
- deviceconfigurationd
- diagnosticspushd
- diskimagescontroller
- distnoted
- donotdisturbd
- dprivacyd
- druid
- dtfileserviced
- duetexpertd
- exchangesyncd
- extensionkitservice
- facemetricsd
- findmydeviced
- findmylocated
- fseventsd
- fskitd
- gamed
- generativeexperiencesd
- generativelearningd
- griddatad
- hangtracerd
- healthappd
- healthcontentd
- healthd
- healthrecordsd
- heartratecoordinatord
- iapd
- icloudwebd
- idamd
- inboxupdaterd
- inputanalyticsd
- installcoordinationd
- intelligenceflowd
- intelligentroutingd
- itunescloudd
- jetpackassetd
- kbd
- keybagd
- knowledgeconstructiond
- linkd
- localizationswitcherd
- localspeechrecognition
- lsd
- lskdP7d
- lskdd
- mc_mobile_tunnel
- mdmd
- mdmuserd
- mmaintenanced
- mobile_diagnostics_relay
- mobileassetd
- mobilerepaird
- motiontrackingd
- mstreamd
- mtmergeprops
- musicd
- nanoappregistryd
- nanopassd
- nanotimekitcompaniond
- navd
- ndoagent
- nsattributedstringagent
- ospredictiond
- otpaird
- passwordbreachd
- pasted
- pcapd
- peakpowermanagerd
- pebbleplayd
- perceptiond
- pfd
- progressd
- proximitycamerad
- proximitycontrold
- recentsd
- remoteappintentsd
- restoreserviced
- searchpartyd
- seld
- sensornetd
- seserviced
- sharereportingd
- shazameventsd
- siriinferenced
- softposreaderd
- sosd
- spaceattributiond
- speechmaintenanced
- spotlightknowledged
- spotlightknowledged.updater
- springboardservicesrelay
- stickersd
- switchd
- swtransparencyd
- symptomsd
- symptomsd-distributed
- sysdiagnosed
- textcontextd
- textunderstandingd
- timed
- toolkitd
- transparencyd
- trustd
- tvremoted
- uarpd
- uarphidd
- userfs_helper
- usernotificationsd
- visualintelligenced
- watchpresenced
- webprivacyd
- wifivelocityd
- xpcroleaccountd

</details>

## Firmware

### ⬆️ Updated (25)

- Firmware/M3/bin/securem3fw-v6x.im4p
- Firmware/SmartIOFirmware_ASCv8.im4p
- Firmware/agx/armfw_g19p.im4p/agx_a000
- Firmware/agx/armfw_g19p.im4p/agx_a010
- Firmware/agx/armfw_g19p.im4p/agx_b000
- Firmware/ane/h19_ane0_fw_perses_v6x.im4p
- Firmware/ane/h19_ane1_fw_perses_v6x.im4p
- Firmware/ansf.t8160.release.im4p
- Firmware/ave/AppleAVE2FW_H19.im4p
- Firmware/image4/exclavecore_bundle.t8160.RELEASE.im4p/exclave_kernel
- Firmware/image4/exclavecore_bundle.t8160.RELEASE.im4p/exclave_pmm_exclave
- Firmware/image4/exclavecore_bundle.t8160.RELEASE.im4p/exclave_roottask
- Firmware/image4/exclavecore_bundle.t8160.RELEASE.im4p/exclave_sharedcache
- Firmware/image4/exclavecore_bundle.t8160.RELEASE.restore.im4p/exclave_kernel
- Firmware/image4/exclavecore_bundle.t8160.RELEASE.restore.im4p/exclave_pmm_exclave
- Firmware/image4/exclavecore_bundle.t8160.RELEASE.restore.im4p/exclave_roottask
- Firmware/image4/exclavecore_bundle.t8160.RELEASE.restore.im4p/exclave_sharedcache
- Firmware/isp_bni/adc-boreas-v6x.im4p
- Firmware/msr/t8160.msrf.im4p
- Firmware/msr/t8160.rmsr.im4p
- Firmware/pmp/t8160pmp.im4p
- Firmware/rans.t8160.release.im4p
- Firmware/sptm.t8160.release.im4p
- Firmware/txm.iphoneos.release.im4p
- Firmware/txm.iphoneos.research.im4p

### iBoot

| iOS | Version |
| :-- | :------ |
| 27.2 *(24B5089g)* | mBoot-20457.40.150.0.1 |
| 27.2 *(24B5099f)* | mBoot-20457.40.172.502.1 |

#### 🆕 NEW (7)

- AppleSMCFirmware.bin
- RTKit.bin
- iboot
- iboot_blob31.bin
- iboot_blob32.bin
- iboot_blob34.bin
- iboot_blob35.bin

#### ❌ Removed (10)

- AppleSMCFirmware.bin
- RTKit.bin
- iboot
- iboot_blob04.bin
- iboot_blob08.bin
- iboot_blob17.bin
- iboot_blob31.bin
- iboot_blob32.bin
- iboot_blob34.bin
- iboot_blob35.bin

## DSC

### WebKit

| iOS | Version |
| :-- | :------ |
| 27.2 *(24B5089g)* | 625.2.5.10.1 |
| 27.2 *(24B5099f)* | 625.2.7.1.0 |

### Dylibs

#### 🆕 NEW (2)

- `/System/Library/PrivateFrameworks/PommesRanking.framework/PommesRanking`
- `/System/Library/PrivateFrameworks/SpotlightUIRanking.framework/SpotlightUIRanking`

#### ❌ Removed (6)

- `/System/Library/Frameworks/FoundationModelsCore.framework/FoundationModelsCore`
- `/System/Library/PrivateFrameworks/ChassisTriagePlaneClient.framework/ChassisTriagePlaneClient`
- `/System/Library/PrivateFrameworks/HealthClinicalPrioritization.framework/HealthClinicalPrioritization`
- `/System/Library/PrivateFrameworks/MTInferenceToolLib.framework/MTInferenceToolLib`
- `/System/Library/PrivateFrameworks/NonverbalCues.framework/NonverbalCues`
- `/System/Library/PrivateFrameworks/SiriBaseTypes.framework/SiriBaseTypes`

#### ⬆️ Updated (2099)

- View 2099 updated files

## Files

### 🆕 New

#### IPSW (2)

- `Firmware/Mav25-2.20.04.Release.bbfw`
- `Firmware/Mav25-2.20.04.Release.plist`

#### filesystem (2854)

- View 2854 new files

### ❌ Removed

#### IPSW (2)

- `Firmware/Mav25-2.20.01.Release.bbfw`
- `Firmware/Mav25-2.20.01.Release.plist`

#### filesystem (2440)

- View 2440 removed files

## Localizations

### SystemOS

#### ⬆️ Updated (2)

- SystemOS/System/Library/PrivateFrameworks/SafariSharedUI.framework/en.lproj/Localizable.strings
- SystemOS/System/Library/PrivateFrameworks/SafariSharedUI.framework/en.lproj/Localizable.stringsdict

### FileSystem

#### 🆕 NEW (31)

<details>
  <summary><i>View New</i></summary>

- FileSystem/System/Library/AccessibilityBundles/VoiceOver.axuiservice/VoiceOverSettings.loctable
- FileSystem/System/Library/ExtensionKit/Extensions/FileProviderSupersededAppReplacement.appex/InfoPlist.loctable
- FileSystem/System/Library/ExtensionKit/Extensions/KeyboardAppMigration.appex/InfoPlist.loctable
- FileSystem/System/Library/ExtensionKit/Extensions/PerAppLanguageMigration.appex/InfoPlist.loctable
- FileSystem/System/Library/ExtensionKit/Extensions/ScreenTimeAppDataMigrationExtension.appex/InfoPlist.loctable
- FileSystem/System/Library/ExtensionKit/Extensions/ScreenTimeSettingsAppDataMigrationExtension.appex/InfoPlist.loctable
- FileSystem/System/Library/FlowTools/SnippetService/ResponsePlugins/SiriMailSnippetProviderPlugin.bundle/Localizable.loctable
- FileSystem/System/Library/PreferenceBundles/QuickSwitchDeveloperSettings.bundle/Localizable.loctable
- FileSystem/System/Library/PreferenceBundles/StoragePlugins/PassbookStoragePlugin.bundle/InfoPlist.loctable
- FileSystem/System/Library/PrivateFrameworks/AssistantActionSuggestionSupport.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/CampoUIInternal.framework/Accessibility.loctable
- FileSystem/System/Library/PrivateFrameworks/HealthAgents.framework/PlugIns/HealthAgentsDiagnosticExtension.appex/InfoPlist.loctable
- FileSystem/System/Library/PrivateFrameworks/HealthAgents.framework/PlugIns/HealthAgentsRawDataDiagnosticExtension.appex/InfoPlist.loctable
- FileSystem/System/Library/PrivateFrameworks/HealthDomains.framework/Classifications-7f7e0eb0.loctable
- FileSystem/System/Library/PrivateFrameworks/HealthDomains.framework/MeasureAbout-7f7e0eb0.loctable
- FileSystem/System/Library/PrivateFrameworks/HealthDomains.framework/MeasureClassificationScaleStrings-7f7e0eb0.loctable
- FileSystem/System/Library/PrivateFrameworks/HealthNarrator.framework/Findings.loctable
- FileSystem/System/Library/PrivateFrameworks/IntelligenceFlowRuntime.framework/SearchRestrictionStrings.loctable
- FileSystem/System/Library/Settings/SuggestedActionsSettings.settings/SuggestedActionsSettings.loctable
- FileSystem/private/var/staged_system_apps/FindMy.app/Frameworks/FindMyAppCore.framework/SignificantChange.loctable
- FileSystem/private/var/staged_system_apps/Health.app/Insights-HeuristicCycleTracking-Localizable.loctable
- FileSystem/private/var/staged_system_apps/Health.app/Insights-HeuristicDaytimeVitals-Localizable.loctable
- FileSystem/private/var/staged_system_apps/Health.app/Insights-HeuristicFallback-Activity-Localizable.loctable
- FileSystem/private/var/staged_system_apps/Health.app/Insights-HeuristicFallback-CycleTracking-Localizable.loctable
- FileSystem/private/var/staged_system_apps/Health.app/Insights-HeuristicFallback-Heart-Localizable.loctable
- FileSystem/private/var/staged_system_apps/Health.app/Insights-HeuristicFallback-Sleep-Localizable.loctable
- FileSystem/private/var/staged_system_apps/Health.app/Insights-HeuristicHeart-Localizable.loctable
- FileSystem/private/var/staged_system_apps/Health.app/Insights-HeuristicSleep-Localizable.loctable
- FileSystem/private/var/staged_system_apps/Health.app/Insights-HeuristicVitals-Localizable.loctable
- FileSystem/private/var/staged_system_apps/Health.app/Insights-Localizable.loctable
- FileSystem/private/var/staged_system_apps/MobileSafari.app/PlugIns/SafariWidgetExtension.appex/AppIntents.loctable

</details>

#### ❌ Removed (18)

- `FileSystem/System/Library/ExtensionKit/Extensions/FileProviderAppMigration.appex/InfoPlist.loctable`
- `FileSystem/System/Library/ExtensionKit/Extensions/StorageSettingsIntentsExtension.appex/Localizable.loctable`
- `FileSystem/System/Library/LocationBundles/RelevanceIntelligence.bundle/InfoPlist.loctable`
- `FileSystem/System/Library/NanoTimeKit/FaceBundles/NTKVaporFaceBundleCompanion.bundle/Vapor-Companion.loctable`
- `FileSystem/System/Library/PrivateFrameworks/HealthBalance.framework/Localizable-AllDayHRV.loctable`
- `FileSystem/System/Library/PrivateFrameworks/HealthDomains.framework/Classifications-MULBERRY.loctable`
- `FileSystem/System/Library/PrivateFrameworks/HealthDomains.framework/MeasureClassificationScaleStrings-MULBERRY.loctable`
- `FileSystem/System/Library/UsageBundles/PassbookUsageBundle.bundle/InfoPlist.loctable`
- `FileSystem/private/var/staged_system_apps/Health.app/Omakase-HeuristicCycleTracking-Localizable.loctable`
- `FileSystem/private/var/staged_system_apps/Health.app/Omakase-HeuristicDaytimeVitals-Localizable.loctable`
- `FileSystem/private/var/staged_system_apps/Health.app/Omakase-HeuristicFallback-Activity-Localizable.loctable`
- `FileSystem/private/var/staged_system_apps/Health.app/Omakase-HeuristicFallback-CycleTracking-Localizable.loctable`
- `FileSystem/private/var/staged_system_apps/Health.app/Omakase-HeuristicFallback-Heart-Localizable.loctable`
- `FileSystem/private/var/staged_system_apps/Health.app/Omakase-HeuristicFallback-Sleep-Localizable.loctable`
- `FileSystem/private/var/staged_system_apps/Health.app/Omakase-HeuristicHeart-Localizable.loctable`
- `FileSystem/private/var/staged_system_apps/Health.app/Omakase-HeuristicSleep-Localizable.loctable`
- `FileSystem/private/var/staged_system_apps/Health.app/Omakase-HeuristicVitals-Localizable.loctable`
- `FileSystem/private/var/staged_system_apps/Health.app/Omakase-Localizable.loctable`

#### ⬆️ Updated (275)

<details>
  <summary><i>View Updated</i></summary>

- FileSystem/Applications/AirDropUI.app/Localizable.loctable
- FileSystem/Applications/CarPlaySettings.app/Localizable.loctable
- FileSystem/Applications/CheckerBoard.app/Localizable.loctable
- FileSystem/Applications/CompanionSetup.app/Localizable.loctable
- FileSystem/Applications/CredentialSharingUIViewService.app/Credential_Localizable.loctable
- FileSystem/Applications/CredentialSharingUIViewService.app/ShareableCredential_Localizable.loctable
- FileSystem/Applications/Diagnostics.app/Localizable-Assessment.loctable
- FileSystem/Applications/Diagnostics.app/Localizable-V68.loctable
- FileSystem/Applications/Enhanced Logging.app/Localizable-DEDescriptions.loctable
- FileSystem/Applications/HDSViewService.app/Localizable.loctable
- FileSystem/Applications/LimitedModeShieldApp.app/Frameworks/AppManagedFeaturesUI.framework/Localizable.loctable
- FileSystem/Applications/Setup.app/en.lproj/Localizable.strings
- FileSystem/Applications/SharingViewService.app/Localizable.loctable
- FileSystem/Applications/SubcredentialUIService.app/Credential_Localizable.loctable
- FileSystem/Applications/SubcredentialUIService.app/ShareableCredential_Localizable.loctable
- FileSystem/Applications/WritingToolsUIService.app/Localizable.loctable
- FileSystem/System/Library/AccessibilityBundles/ConversationKit.axbundle/Accessibility.loctable
- FileSystem/System/Library/AccessibilityBundles/SafariServices.axbundle/SafariServicesAccessibility.loctable
- FileSystem/System/Library/AccessibilityBundles/SpringBoard.axbundle/Accessibility.loctable
- FileSystem/System/Library/AppPlaceholders/Health.app/InfoPlist.loctable
- FileSystem/System/Library/AppPlaceholders/MobileTimer.app/InfoPlist.loctable
- FileSystem/System/Library/AppPlaceholders/Podcasts.app/InfoPlist.loctable
- FileSystem/System/Library/AppRemovalServices/com.apple.podcasts.appremoval.xpc/Localizable.loctable
- FileSystem/System/Library/Assistant/Plugins/Podcasts.assistantBundle/Localizable.loctable
- FileSystem/System/Library/BridgeManifests/BridgeManifests.bundle/SettingsSearchManifest-com.apple.AccessibilitySettings.axbundle.loctable
- FileSystem/System/Library/BridgeManifests/BridgeManifests.bundle/SettingsSearchManifest-com.apple.weatherbridgesettings.loctable
- FileSystem/System/Library/Carrier Bundles/iPhone/Default.bundle/CellBroadcast.loctable
- FileSystem/System/Library/CoreServices/CoreServicesUIAgent.app/Localizable.loctable
- FileSystem/System/Library/CoreServices/MobileCoreTypes.bundle/InfoPlist.loctable
- FileSystem/System/Library/CoreServices/VoiceOverTouch.app/VOTLocalizedStrings.loctable
- FileSystem/System/Library/ExtensionKit/Extensions/GPUIExtension.appex/Localizable.loctable
- FileSystem/System/Library/ExtensionKit/Extensions/GameCenterSettingsDeviceExpertExtension.appex/Localizable.loctable
- FileSystem/System/Library/ExtensionKit/Extensions/GeneralSettingsIntents.appex/Localizable.loctable
- FileSystem/System/Library/ExtensionKit/Extensions/PasswordManagerAppIntentsExtension.appex/Localizable.loctable
- FileSystem/System/Library/ExtensionKit/Extensions/PodcastsSettingsAppIntentsExtension.appex/Localizable.loctable
- FileSystem/System/Library/ExtensionKit/Extensions/PrivacyAppIntents.appex/Localizable.loctable
- FileSystem/System/Library/ExtensionKit/Extensions/StorageSettingsIntentsExtension.appex/AppIntents.loctable
- FileSystem/System/Library/ExtensionKit/Extensions/WritingToolsAppIntentsExtension.appex/Localizable.loctable
- FileSystem/System/Library/FlowTools/Tools/SiriFindMyFlowTools.flowtool/Localizable.loctable
- FileSystem/System/Library/FlowTools/Tools/SiriMailFlowTools.flowtool/Localizable.loctable
- FileSystem/System/Library/Frameworks/AppManagedFeatures.framework/Localizable.loctable
- FileSystem/System/Library/Frameworks/ContactsUI.framework/PlugIns/MonogramPosterExtension.appex/Localizable.loctable
- FileSystem/System/Library/Frameworks/FileProvider.framework/FileProvider.loctable
- FileSystem/System/Library/Frameworks/HealthKit.framework/Localizable-Assessments.loctable
- FileSystem/System/Library/Frameworks/PassKit.framework/Credential_Localizable.loctable
- FileSystem/System/Library/Frameworks/PassKit.framework/Identity_Localizable.loctable
- FileSystem/System/Library/Frameworks/PassKit.framework/Localizable.loctable
- FileSystem/System/Library/Frameworks/PassKit.framework/Payment_Localizable.loctable
- FileSystem/System/Library/Frameworks/PassKit.framework/ShareableCredential_Localizable.loctable
- FileSystem/System/Library/Frameworks/PassKit.framework/pass_localizable.loctable
- FileSystem/System/Library/Frameworks/ReplayKit.framework/Localizable-V68.loctable
- FileSystem/System/Library/Health/FeedItemPlugins/SurveyKitAppPlugin.healthplugin/Localizable.loctable
- FileSystem/System/Library/NanoPreferenceBundles/Applications/PodcastsBridgeSettings.bundle/Localizable.loctable
- FileSystem/System/Library/NanoPreferenceBundles/Applications/SessionTrackerAppSettings.bundle/SessionTrackerAppSettings.loctable
- FileSystem/System/Library/NanoPreferenceBundles/General/NanoControlCenterBridgeSettings.bundle/Localizable.loctable
- FileSystem/System/Library/NanoPreferenceBundles/SetupBundles/ActivityBridgeSetup.bundle/ActivitySetup.loctable
- FileSystem/System/Library/NanoTimeKit/FaceBundles/NTKVaporFaceBundleCompanion.bundle/Vapor.loctable
- FileSystem/System/Library/OnBoardingBundles/com.apple.onboarding.advertising.bundle/Advertising.loctable
- FileSystem/System/Library/OnBoardingBundles/com.apple.onboarding.airdrop.bundle/AirDrop.loctable
- FileSystem/System/Library/OnBoardingBundles/com.apple.onboarding.appleaccounttvprofile.bundle/AppleAccountTVProfile.loctable
- FileSystem/System/Library/OnBoardingBundles/com.apple.onboarding.applearcade.bundle/AppleArcade.loctable
- FileSystem/System/Library/OnBoardingBundles/com.apple.onboarding.appstore.bundle/AppStore.loctable
- FileSystem/System/Library/OnBoardingBundles/com.apple.onboarding.familysharing.bundle/FamilySharing.loctable
- FileSystem/System/Library/OnBoardingBundles/com.apple.onboarding.fitnessplus.bundle/FitnessPlus.loctable
- FileSystem/System/Library/OnBoardingBundles/com.apple.onboarding.freeform.bundle/Freeform.loctable
- FileSystem/System/Library/OnBoardingBundles/com.apple.onboarding.gamecenter.bundle/GameCenter.loctable
- FileSystem/System/Library/OnBoardingBundles/com.apple.onboarding.games.bundle/Games.loctable
- FileSystem/System/Library/OnBoardingBundles/com.apple.onboarding.locationservices.bundle/LocationServices.loctable
- FileSystem/System/Library/OnBoardingBundles/com.apple.onboarding.mysports.bundle/MySports.loctable
- FileSystem/System/Library/OnBoardingBundles/com.apple.onboarding.referenceimage.bundle/AppleReferenceImage.loctable
- FileSystem/System/Library/OnBoardingBundles/com.apple.onboarding.safari.bundle/Safari.loctable
- FileSystem/System/Library/OnBoardingBundles/com.apple.onboarding.safetyFeatures.bundle/SafetyFeatures.loctable
- FileSystem/System/Library/OnBoardingBundles/com.apple.onboarding.tvapp.bundle/TVApp.loctable
- FileSystem/System/Library/OnBoardingBundles/com.apple.onboarding.tvprovider.bundle/TVProvider.loctable
- FileSystem/System/Library/OnBoardingBundles/com.apple.onboarding.wallet.bundle/Wallet.loctable
- FileSystem/System/Library/PreferenceBundles/AccessibilitySettings.bundle/Accessibility.loctable
- FileSystem/System/Library/PreferenceBundles/AccessibilitySettings.bundle/SiriSettings.loctable
- FileSystem/System/Library/PreferenceBundles/BatteryUsageUI.bundle/BatteryUI.loctable
- FileSystem/System/Library/PreferenceBundles/FitnessSettings.bundle/Localizable.loctable
- FileSystem/System/Library/PreferenceBundles/KeyboardSettingsBundle.bundle/KeyboardLayouts.loctable
- FileSystem/System/Library/PreferenceBundles/MobileSlideShowSettings.bundle/Photos.loctable
- FileSystem/System/Library/PreferenceBundles/NotificationsSettings.bundle/NotificationsSettings.loctable
- FileSystem/System/Library/PreferenceBundles/PrivacyAndSecuritySettings.bundle/Localizable.loctable
- FileSystem/System/Library/PreferenceBundles/TVSettings.bundle/Localizable-SimpleProfilesPersonal.loctable
- FileSystem/System/Library/PreferenceBundles/TVSettings.bundle/TVSettings.loctable
- FileSystem/System/Library/PreferenceBundles/TetsuoNotifications.bundle/Localizable.loctable
- FileSystem/System/Library/PreferenceBundles/VisionCompanionSettings.bundle/Localizable.loctable
- FileSystem/System/Library/PreferenceBundles/VoiceControlSettings.bundle/CommandAndControlSettings.loctable
- FileSystem/System/Library/PreferenceBundles/VoiceMemosSettings.bundle/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/AccessibilitySharedUISupport.framework/LocalizedStrings-AXAction.loctable
- FileSystem/System/Library/PrivateFrameworks/AccessibilityUtilities.framework/GeneralAccessibility.loctable
- FileSystem/System/Library/PrivateFrameworks/AgentCanvasUI.framework/Feedback.loctable
- FileSystem/System/Library/PrivateFrameworks/AnnounceAppIntents.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/AppIntentSchemas.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/AppManagedFeaturesUI.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/AppSystemSettingsUI.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/AppleIDSetup.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/AppleMediaServicesUI.framework/en.lproj/Localizable.strings
- FileSystem/System/Library/PrivateFrameworks/AssistantIsland.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/Blackbeard.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/CAFUI.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/CRShipModeUI.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/CampoUIInternal.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/ChatKit.framework/ChatKit.loctable
- FileSystem/System/Library/PrivateFrameworks/CommunicationsUI.framework/CommunicationsUI.loctable
- FileSystem/System/Library/PrivateFrameworks/ContactlessReaderUI.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/ConversationKit.framework/ConversationKit.loctable
- FileSystem/System/Library/PrivateFrameworks/CoreRepairCore.framework/Localizable-V68.loctable
- FileSystem/System/Library/PrivateFrameworks/CoreRepairKit.framework/Localizable-V68.loctable
- FileSystem/System/Library/PrivateFrameworks/DMCUtilities.framework/DMCLocalizable.loctable
- FileSystem/System/Library/PrivateFrameworks/DocumentManager.framework/en.lproj/Localizable.strings
- FileSystem/System/Library/PrivateFrameworks/FMFindingUI.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/FamilyCircle.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/FamilyCircleUI.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/FindMyCore.framework/Intelligence+Assistant.loctable
- FileSystem/System/Library/PrivateFrameworks/FindMyCore.framework/Intelligence.loctable
- FileSystem/System/Library/PrivateFrameworks/FindMyUICore.framework/EmbeddedPeople.loctable
- FileSystem/System/Library/PrivateFrameworks/FindMyUICore.framework/RepairViewLocalized.loctable
- FileSystem/System/Library/PrivateFrameworks/FitnessCoachingCore.framework/Localizable-HealthDashboard.loctable
- FileSystem/System/Library/PrivateFrameworks/FitnessMachineServices.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/FitnessSummary.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/GameCenterUI.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/GameCenterUICore.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/GameStoreKit.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/HealthBalanceAppPlugin.framework/Localizable-AllDayHRV.loctable
- FileSystem/System/Library/PrivateFrameworks/HealthDomains.framework/CategoryStatements.loctable
- FileSystem/System/Library/PrivateFrameworks/HealthDomains.framework/Escalations.loctable
- FileSystem/System/Library/PrivateFrameworks/HealthDomains.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/HealthDomains.framework/Measures.loctable
- FileSystem/System/Library/PrivateFrameworks/HealthEvaluationsUI.framework/HealthEvaluationsUI-Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/HealthExperienceUI.framework/Localizable-HealthProfile.loctable
- FileSystem/System/Library/PrivateFrameworks/HealthExperienceUI.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/HealthIntelligence.framework/CategoryIntelligenceSemantics.loctable
- FileSystem/System/Library/PrivateFrameworks/HealthIntelligence.framework/ClassificationIntelligenceSemantics.loctable
- FileSystem/System/Library/PrivateFrameworks/HealthIntelligence.framework/IntelligenceSemantics.loctable
- FileSystem/System/Library/PrivateFrameworks/HealthIntelligence.framework/QuantityIntelligenceSemantics.loctable
- FileSystem/System/Library/PrivateFrameworks/HealthMobilityUI.framework/HealthMobilityUI-Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/HealthNarrator.framework/Headlines.loctable
- FileSystem/System/Library/PrivateFrameworks/HealthPlansUI.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/HealthRecordsUI.framework/HealthRecordsUI-Localizable-MedicalHistory.loctable
- FileSystem/System/Library/PrivateFrameworks/HealthRecordsUI.framework/HealthRecordsUI-Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/HealthReportCoreUI.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/HealthReportUI.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/HealthUI.framework/HealthUI-Localizable-Classifications.loctable
- FileSystem/System/Library/PrivateFrameworks/HealthUI.framework/HealthUI-Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/Home.framework/HFLocalizable.loctable
- FileSystem/System/Library/PrivateFrameworks/HomeDataModel.framework/HFLocalizable.loctable
- FileSystem/System/Library/PrivateFrameworks/HomeDataModel.framework/HFSensitiveStrings-CameraRefresh.loctable
- FileSystem/System/Library/PrivateFrameworks/HomeKitDaemon.framework/HomeKitDaemon-IntelligentNotifications.loctable
- FileSystem/System/Library/PrivateFrameworks/HomeKitDaemon.framework/HomeKitDaemon.loctable
- FileSystem/System/Library/PrivateFrameworks/HomeKitDaemonLegacy.framework/HomeKitDaemon.loctable
- FileSystem/System/Library/PrivateFrameworks/HomePlatformSettingsUI.framework/PlugIns/HPSUIViewService.appex/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/HomeUI.framework/HUSensitiveStrings-AccessorySetup.loctable
- FileSystem/System/Library/PrivateFrameworks/HomeUI.framework/HUSensitiveStrings-ChinaDataErase.loctable
- FileSystem/System/Library/PrivateFrameworks/HomeUI.framework/HUSensitiveStrings-HomeIntelligence.loctable
- FileSystem/System/Library/PrivateFrameworks/HomeUI2.framework/HU2SensitiveStrings-CameraRefresh.loctable
- FileSystem/System/Library/PrivateFrameworks/HomeUI2.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/ImagePlaygroundInternal.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/IntelligenceFlow.framework/PlannerModelFacingErrors.loctable
- FileSystem/System/Library/PrivateFrameworks/IntelligenceFlowPlannerRuntime.framework/PlannerModelFacingErrors.loctable
- FileSystem/System/Library/PrivateFrameworks/IntelligenceFlowPlannerSupport.framework/PlannerModelFacingErrors.loctable
- FileSystem/System/Library/PrivateFrameworks/IntelligenceFlowRuntime.framework/PlannerModelFacingErrors.loctable
- FileSystem/System/Library/PrivateFrameworks/KeyboardSettings.framework/KeyboardLayouts.loctable
- FileSystem/System/Library/PrivateFrameworks/LabKitUI.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/MailUI.framework/AppIntents.loctable
- FileSystem/System/Library/PrivateFrameworks/ManagedConfiguration.framework/Errors.loctable
- FileSystem/System/Library/PrivateFrameworks/MediaCoreUI.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/MediaRemote.framework/MediaRemote.loctable
- FileSystem/System/Library/PrivateFrameworks/MedicalIDUI.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/MobileWiFi.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/NDOUI.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/NewDeviceOutreachUI.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/NewsUI2.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/NotesShared.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/OmniSearch.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/PhotoLibrary.framework/PhotoLibraryProvenance.loctable
- FileSystem/System/Library/PrivateFrameworks/PhotosUICore.framework/LemonadeLocalizable.loctable
- FileSystem/System/Library/PrivateFrameworks/PhotosUICore.framework/PhotosUICore.loctable
- FileSystem/System/Library/PrivateFrameworks/PhotosUICore.framework/PhotosUICoreProvenance.loctable
- FileSystem/System/Library/PrivateFrameworks/PhotosUICore.framework/PhotosUICoreSharedAlbums.loctable
- FileSystem/System/Library/PrivateFrameworks/PhotosUICore.framework/PhotosUICoreSharedCollections.loctable
- FileSystem/System/Library/PrivateFrameworks/PhotosUIEdit.framework/PhotosUIEdit-EditAI.loctable
- FileSystem/System/Library/PrivateFrameworks/PhotosUIPrivate.framework/PhotosUI.loctable
- FileSystem/System/Library/PrivateFrameworks/PodcastsFoundation.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/PodcastsKit.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/PodcastsUI.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/PowerLog.framework/BatteryUI.loctable
- FileSystem/System/Library/PrivateFrameworks/ProxCardKit.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/RemindersAppIntents.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/RemoteManagement.framework/XPCServices/DeviceConfigurationSubscriber.xpc/Configurations.loctable
- FileSystem/System/Library/PrivateFrameworks/RemoteManagement.framework/XPCServices/DeviceConfigurationSubscriber.xpc/Keys.loctable
- FileSystem/System/Library/PrivateFrameworks/RemoteManagement.framework/XPCServices/ManagedSettingsSubscriber.xpc/CustomKeys.loctable
- FileSystem/System/Library/PrivateFrameworks/RemoteManagement.framework/XPCServices/ManagedSettingsSubscriber.xpc/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/SFSymbols.framework/CoreGlyphs.bundle/name_aliases.strings
- FileSystem/System/Library/PrivateFrameworks/SFSymbols.framework/CoreGlyphs.bundle/nofill_to_fill.strings
- FileSystem/System/Library/PrivateFrameworks/SFSymbols.framework/CoreGlyphs.bundle/symbol_restrictions.strings
- FileSystem/System/Library/PrivateFrameworks/SFSymbols.framework/CoreGlyphsPrivate.bundle/name_aliases.strings
- FileSystem/System/Library/PrivateFrameworks/SFSymbols.framework/CoreGlyphsPrivate.bundle/nofill_to_fill.strings
- FileSystem/System/Library/PrivateFrameworks/SFSymbols.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/SIMSetupSupport.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/SPShared.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/ScreenTimeSettingsServicesUI.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/Settings/GeneralSettingsUI.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/SetupAssistantSoftwareUpdateUI.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/Sharing.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/SiriCalendarUI.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/SiriCloudSettings.framework/Localizable-Availability.loctable
- FileSystem/System/Library/PrivateFrameworks/SiriCloudSettings.framework/Localizable-Settings.loctable
- FileSystem/System/Library/PrivateFrameworks/SiriSetup.framework/AppAccessSettings.loctable
- FileSystem/System/Library/PrivateFrameworks/SiriSetup.framework/Localizable-Availability.loctable
- FileSystem/System/Library/PrivateFrameworks/SiriSetup.framework/Localizable-Linwood.loctable
- FileSystem/System/Library/PrivateFrameworks/SiriSetup.framework/Localizable-Settings.loctable
- FileSystem/System/Library/PrivateFrameworks/SiriSetup.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/StorageUI.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/SurveyKitUI.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/TranslationUI.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/TrustInsightsUI.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/UIKitCore.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/UserNotificationsUIKit.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/VideosUI.framework/Localizable-SimpleProfilesPersonal.loctable
- FileSystem/System/Library/PrivateFrameworks/VideosUI.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/VisualIntelligenceUI.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/VoiceMemos.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/VoiceOverServices.framework/VoiceOverCommands.loctable
- FileSystem/System/Library/PrivateFrameworks/WatchControlSettings.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/WelcomeKit.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/WellnessUI.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/WorkflowEditor.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/WorkflowKit.framework/Localizable.loctable
- FileSystem/System/Library/PrivateFrameworks/WorkoutUI.framework/Localizable-Cobalt.loctable
- FileSystem/System/Library/ScreenReader/BrailleDrivers/GenericHID.brailledriver/InfoPlist.loctable
- FileSystem/System/Library/UserNotifications/Bundles/com.apple.CompanionNotifications.bundle/Localizable.loctable
- FileSystem/System/Library/UserNotifications/Bundles/com.apple.asktod.bundle/Localizable.loctable
- FileSystem/System/Library/UserNotifications/Bundles/com.apple.mobiletimer.bundle/InfoPlist.loctable
- FileSystem/private/var/staged_system_apps/AppleVisionProApp.app/Localizable.loctable
- FileSystem/private/var/staged_system_apps/Bridge.app/Localizable.loctable
- FileSystem/private/var/staged_system_apps/FindMy.app/Localizable-DIMPLEKEY.loctable
- FileSystem/private/var/staged_system_apps/FindMy.app/Localizable-MOONDRAGON.loctable
- FileSystem/private/var/staged_system_apps/FindMy.app/Localizable.loctable
- FileSystem/private/var/staged_system_apps/Fitness.app/ActivitySetup.loctable
- FileSystem/private/var/staged_system_apps/Fitness.app/Localizable-Cobalt.loctable
- FileSystem/private/var/staged_system_apps/Health.app/InfoPlist.loctable
- FileSystem/private/var/staged_system_apps/Health.app/Localizable-Pushes-Dashboard-Headlines.loctable
- FileSystem/private/var/staged_system_apps/Home.app/PlugIns/HomeWidget.appex/HFLocalizable.loctable
- FileSystem/private/var/staged_system_apps/Home.app/PlugIns/HomeWidgetLockScreen.appex/HFLocalizable.loctable
- FileSystem/private/var/staged_system_apps/Image Playground.app/Extensions/GenerativePlaygroundAppIntents.appex/Localizable.loctable
- FileSystem/private/var/staged_system_apps/Image Playground.app/Localizable.loctable
- FileSystem/private/var/staged_system_apps/Image Playground.app/PlugIns/GenerativePlaygroundMessagesAppExtension.appex/Localizable.loctable
- FileSystem/private/var/staged_system_apps/Maps.app/Localizable.loctable
- FileSystem/private/var/staged_system_apps/Maps.app/PlugIns/SiriTrafficIncidents.appex/Localizable.loctable
- FileSystem/private/var/staged_system_apps/MobileNotes.app/Localizable.loctable
- FileSystem/private/var/staged_system_apps/MobileNotes.app/PlugIns/com.apple.mobilenotes.EditorExtension.appex/Localizable.loctable
- FileSystem/private/var/staged_system_apps/MobileNotes.app/PlugIns/com.apple.mobilenotes.SharingExtension.appex/Localizable.loctable
- FileSystem/private/var/staged_system_apps/MobileNotes.app/PlugIns/com.apple.mobilenotes.WidgetExtension.appex/Localizable.loctable
- FileSystem/private/var/staged_system_apps/MobileTimer.app/InfoPlist.loctable
- FileSystem/private/var/staged_system_apps/Podcasts.app/Frameworks/NowPlayingUI.framework/Localizable.loctable
- FileSystem/private/var/staged_system_apps/Podcasts.app/Frameworks/PodcastsAppEntities.framework/Localizable.loctable
- FileSystem/private/var/staged_system_apps/Podcasts.app/Frameworks/PodcastsAppIntents.framework/Localizable.loctable
- FileSystem/private/var/staged_system_apps/Podcasts.app/Frameworks/PodcastsPlayback.framework/Localizable.loctable
- FileSystem/private/var/staged_system_apps/Podcasts.app/Frameworks/PodcastsWidgetKit.framework/Localizable.loctable
- FileSystem/private/var/staged_system_apps/Podcasts.app/Frameworks/SWAIPodcastsAppIntents.framework/Localizable.loctable
- FileSystem/private/var/staged_system_apps/Podcasts.app/Frameworks/ShelfKit.framework/Localizable.loctable
- FileSystem/private/var/staged_system_apps/Podcasts.app/InfoPlist.loctable
- FileSystem/private/var/staged_system_apps/Podcasts.app/Localizable.loctable
- FileSystem/private/var/staged_system_apps/Podcasts.app/PlugIns/PodcastsAnnouncementsNotificationExtension.appex/Localizable.loctable
- FileSystem/private/var/staged_system_apps/Podcasts.app/PlugIns/PodcastsClassKitExtension.appex/Localizable.loctable
- FileSystem/private/var/staged_system_apps/Podcasts.app/PlugIns/PodcastsNotificationExtension.appex/Localizable.loctable
- FileSystem/private/var/staged_system_apps/Podcasts.app/PlugIns/PodcastsWidget.appex/Localizable.loctable
- FileSystem/private/var/staged_system_apps/Podcasts.app/PlugIns/com.apple.podcasts.DiagnosticExtension.appex/Localizable.loctable
- FileSystem/private/var/staged_system_apps/Podcasts.app/PlugIns/com.apple.podcasts.SpotlightIndexExtension.appex/Localizable.loctable
- FileSystem/private/var/staged_system_apps/Preview.app/Frameworks/ContentInfoViewer.framework/Localizable.loctable
- FileSystem/private/var/staged_system_apps/SequoiaTranslator.app/Localizable.loctable
- FileSystem/private/var/staged_system_apps/Shortcuts.app/Localizable.loctable
- FileSystem/private/var/staged_system_apps/VoiceMemos.app/Localizable.loctable
- FileSystem/private/var/staged_system_apps/VoiceMemos.app/PlugIns/VoiceMemosShareExtension.appex/Localizable.loctable

</details>

## Feature Flags

### filesystem

#### 🆕 NEW (1)

<details>
  <summary><i>View New</i></summary>

##### TrueGamma.plist

>  `Unified/Domain/TrueGamma.plist`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
	<key>TrueGamma</key>
	<dict>
		<key>Attributes</key>
		<dict>
			<key>TargetRelease</key>
			<string>27.A</string>
		</dict>
		<key>Description</key>
		<string>True Gamma UFF</string>
		<key>DevelopmentPhase</key>
		<string>UnderDevelopment</string>
		<key>DisplayName</key>
		<string>True Gamma UFF</string>
		<key>State</key>
		<string>dynamic</string>
	</dict>
</dict>
</plist>

```

</details>

#### ❌ Removed (2)

- `Unified/Domain/Health.plist`
- `Unified/Domain/UnifiedFeatureFlagsDemo.plist`

#### ⬆️ Updated (22)

- Domain/AppIntentsServices.plist
- Domain/AppleAccount.plist
- Domain/AppleIDSetup.plist
- Domain/AppleMediaServices.plist
- Domain/CoreCDP.plist
- Domain/CoreRoutine.plist
- Domain/DocumentManager.plist
- Domain/FoundationModels.plist
- Domain/GenerativeLearningPlatform.plist
- Domain/Health.plist
- Domain/HealthDaemon.plist
- Domain/Home.plist
- Domain/HomeApp.plist
- Domain/HomeEnergy.plist
- Domain/IntelligenceFlow.plist
- Domain/Link.plist
- Domain/Podcasts.plist
- Domain/Reminders.plist
- Domain/Security.plist
- Domain/Siri.plist
- Domain/terminus.plist
- Unified/Domain/Wallet.plist

## EOF
