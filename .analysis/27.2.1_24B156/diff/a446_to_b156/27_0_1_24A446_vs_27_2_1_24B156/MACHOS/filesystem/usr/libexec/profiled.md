## profiled

> `/usr/libexec/profiled`

### Sections with Same Size but Changed Content

- `__TEXT.__gcc_except_tab`
- `__TEXT.__constg_swiftt`
- `__TEXT.__swift5_typeref`
- `__TEXT.__swift5_proto`
- `__TEXT.__info_plist`
- `__TEXT.__unwind_info`
- `__TEXT.__eh_frame`
- `__DATA_CONST.__const`
- `__DATA_CONST.__objc_classlist`
- `__DATA_CONST.__objc_catlist`
- `__DATA_CONST.__objc_protolist`
- `__DATA_CONST.__objc_protorefs`
- `__DATA_CONST.__objc_superrefs`
- `__DATA_CONST.__objc_intobj`
- `__DATA_CONST.__objc_arraydata`
- `__DATA_CONST.__objc_arrayobj`
- `__DATA_CONST.__objc_dictobj`
- `__DATA_CONST.__auth_ptr`
- `__DATA.__objc_data`

```diff

-2483.2.6.0.0
-  __TEXT.__text: 0xc8fb4
-  __TEXT.__auth_stubs: 0x2910
-  __TEXT.__objc_stubs: 0x13480
-  __TEXT.__objc_methlist: 0x6284
-  __TEXT.__const: 0x137e
+2483.40.19.0.0
+  __TEXT.__text: 0xc97f8
+  __TEXT.__auth_stubs: 0x2a20
+  __TEXT.__objc_stubs: 0x134a0
+  __TEXT.__objc_methlist: 0x6214
+  __TEXT.__const: 0x138e
   __TEXT.__gcc_except_tab: 0x1210
-  __TEXT.__oslogstring: 0xfeb0
-  __TEXT.__cstring: 0xa8ea
-  __TEXT.__objc_methname: 0x16c13
+  __TEXT.__oslogstring: 0x100b0
+  __TEXT.__cstring: 0xaa4a
+  __TEXT.__objc_methname: 0x16c37
   __TEXT.__objc_classname: 0xbfe
-  __TEXT.__objc_methtype: 0x2412
+  __TEXT.__objc_methtype: 0x23b2
   __TEXT.__constg_swiftt: 0xe94
   __TEXT.__swift5_typeref: 0x804
   __TEXT.__swift5_reflstr: 0xee6

   __TEXT.__unwind_info: 0x1b70
   __TEXT.__eh_frame: 0x190
   __DATA_CONST.__const: 0x3048
-  __DATA_CONST.__cfstring: 0x86c0
+  __DATA_CONST.__cfstring: 0x8740
   __DATA_CONST.__objc_classlist: 0x2f8
   __DATA_CONST.__objc_catlist: 0x1e8
   __DATA_CONST.__objc_protolist: 0x78

   __DATA_CONST.__objc_arraydata: 0x38
   __DATA_CONST.__objc_arrayobj: 0x30
   __DATA_CONST.__objc_dictobj: 0x50
-  __DATA_CONST.__auth_got: 0x1498
-  __DATA_CONST.__got: 0x2118
+  __DATA_CONST.__auth_got: 0x1520
+  __DATA_CONST.__got: 0x2150
   __DATA_CONST.__auth_ptr: 0x300
-  __DATA.__objc_const: 0x70b0
-  __DATA.__objc_selrefs: 0x54d8
+  __DATA.__objc_const: 0x7090
+  __DATA.__objc_selrefs: 0x54e0
   __DATA.__objc_ivar: 0x204
   __DATA.__objc_data: 0x1ea8
-  __DATA.__data: 0x8f8
-  __DATA.__common: 0x48
+  __DATA.__data: 0x900
+  __DATA.__common: 0x60
   __DATA.__bss: 0x748
   - /System/Library/Frameworks/Accounts.framework/Accounts
   - /System/Library/Frameworks/CFNetwork.framework/CFNetwork

   - /usr/lib/swift/libswiftXPC.dylib
   - /usr/lib/swift/libswift_Builtin_float.dylib
   - /usr/lib/swift/libswiftos.dylib
-  Functions: 2741
-  Symbols:   1797
-  CStrings:  5764
+  Functions: 2738
+  Symbols:   1819
+  CStrings:  5782
 
Symbols:
+ _$s2os12OSSignpostIDV3logACSo03OS_a1_D0C_tcfC
+ _$s2os12OSSignpostIDV8rawValues6UInt64Vvg
+ _$s2os12OSSignpostIDVMa
+ _$s2os12OSSignposterV9logHandleSo03OS_a1_C0Cvg
+ _$s2os12OSSignposterV9subsystem8categoryACSS_SStcfC
+ _$s2os12OSSignposterVMa
+ _$s2os15OSSignpostErrorO9doubleEndyA2CmFWC
+ _$s2os15OSSignpostErrorOMa
+ _$s2os23OSSignpostIntervalStateC10signpostIDAA0bF0Vvg
+ _$s2os23OSSignpostIntervalStateC2id6isOpenAcA0B2IDV_Sbtcfc
+ _$s2os23OSSignpostIntervalStateCMa
+ _$s2os28checkForErrorAndConsumeState5stateAA010OSSignpostD0OAA0i8IntervalG0C_tF
+ _$sSo18os_signpost_type_ta0A0E3endABvgZ
+ _$sSo18os_signpost_type_ta0A0E5beginABvgZ
+ _$sSo9OS_os_logC0B0E16signpostsEnabledSbvg
+ _$ss12StaticStringV11descriptionSSvg
+ _MCFeaturePairingWithHomeDevicesAllowed
+ _MCGestaltIsHomeAccessory
+ _MCLocalizedStringInTable
+ _MCSendAllowCloudSyncChangedNotification
+ _OBJC_CLASS_$_RMErSSOStore
+ __os_signpost_emit_with_name_impl
+ _swift_release_x27
- _swift_release_x22
CStrings:
+ "%s: shouldDoPostLoginWork: %d"
+ "%{public}s"
+ "-[MCProfileServiceServer workerQueueNotifyUserLoggedIn]"
+ "ERROR_NOT_INTERNAL_VARIANT"
+ "Finished updating user auto lock time if necessary"
+ "INSTALL_PAIRED_COMPANION_CHOOSE_ACCESSORIES"
+ "Localizable-J490"
+ "MCInstaller could not parse installed profile %{public}@: %{public}@"
+ "MCInstaller could not read installed profile %{public}@: %{public}@"
+ "MCInstaller could not read one or more installed profiles. Skipping MDM clean up."
+ "MCInstaller found no stub on disk for installed profile %{public}@"
+ "MCMigrator.MigratePostDataMigrator"
+ "No default value found for auto lock time"
+ "Updating user auto lock time if necessary..."
+ "Updating user auto lock time to %{public}@"
+ "[Error] Interval already ended"
+ "_updateUserAutoLockTimeIfNecessary"
+ "areAnyHomeAccessoriesConfigured"
+ "cleanUpDirtyEnrollmentState"
+ "com.apple.ManagedConfiguration.MCProfileServicer"
+ "defaultValueForSetting:"
+ "enableTelemetry=YES"
+ "enrollmentFlowControllerWithPresenter:managedConfigurationHelper:rmStoreHelper:"
+ "identifiersOfProfilesWithFilterFlags:error:"
+ "installedProfileDataWithIdentifier:error:"
+ "isAuthorizedForOperation:policy:completion:"
+ "ms-synchronizer-applyEffectiveSettings"
+ "restriction_allowPairingWithHomeDevices"
- "INSTALL_PAIRED_COMPANION_HOMEPOD"
- "appSignerIdentityForBundleID:"
- "isAuthorizedForOperation:completion:"
- "provisiongProfileUUIDsForSignerIdentity:completion:"
- "provisioningProfileUUIDsForSignerIdentity:"
- "signerIdentityForBundleID:completion:"
- "syncTrustedCodeSigningIdentitiesWithCompletion:"
- "trustedCodeSigningIdentitiesWithCompletion:"
- "v32@0:8@\"NSString\"16@?<v@?@\"NSSet\"@\"NSError\">24"
- "v32@0:8@\"NSString\"16@?<v@?@\"NSString\"@\"NSError\">24"
```
