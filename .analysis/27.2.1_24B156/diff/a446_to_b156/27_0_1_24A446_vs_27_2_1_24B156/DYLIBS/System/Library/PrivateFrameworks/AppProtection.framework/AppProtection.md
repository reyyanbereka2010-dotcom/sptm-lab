## AppProtection

> `/System/Library/PrivateFrameworks/AppProtection.framework/AppProtection`

```diff

-55.0.0.0.0
-  __TEXT.__text: 0xb1ddc
+55.1.4.0.0
+  __TEXT.__text: 0xb387c
   __TEXT.__delay_helper: 0xdc
-  __TEXT.__objc_methlist: 0x16ec
-  __TEXT.__const: 0x5190
-  __TEXT.__oslogstring: 0x3e98
-  __TEXT.__cstring: 0x3212
+  __TEXT.__objc_methlist: 0x1754
+  __TEXT.__const: 0x51a0
+  __TEXT.__oslogstring: 0x3f38
+  __TEXT.__cstring: 0x33e2
   __TEXT.__gcc_except_tab: 0x14
-  __TEXT.__swift5_typeref: 0x2dca
+  __TEXT.__swift5_typeref: 0x2df6
   __TEXT.__swift5_fieldmd: 0x1ecc
-  __TEXT.__constg_swiftt: 0x36ac
+  __TEXT.__constg_swiftt: 0x36bc
   __TEXT.__swift5_reflstr: 0x1ad1
   __TEXT.__swift5_builtin: 0x140
   __TEXT.__swift5_assocty: 0x468
-  __TEXT.__swift5_capture: 0x17d8
+  __TEXT.__swift5_capture: 0x18cc
   __TEXT.__swift5_protos: 0xc4
   __TEXT.__swift5_proto: 0x330
   __TEXT.__swift5_types: 0x278
   __TEXT.__swift5_mpenum: 0x50
-  __TEXT.__unwind_info: 0x2308
-  __TEXT.__eh_frame: 0x2720
+  __TEXT.__unwind_info: 0x2378
+  __TEXT.__eh_frame: 0x28d0
   __TEXT.__objc_stubs: 0x0
   __TEXT.__auth_stubs: 0x0
   __TEXT.__objc_classname: 0x0
   __TEXT.__objc_methname: 0x0
   __TEXT.__objc_methtype: 0x0
-  __DATA_CONST.__const: 0x380
+  __DATA_CONST.__const: 0x388
   __DATA_CONST.__objc_classlist: 0x298
-  __DATA_CONST.__objc_protolist: 0x1c8
+  __DATA_CONST.__objc_protolist: 0x1d8
   __DATA_CONST.__objc_imageinfo: 0x8
-  __DATA_CONST.__objc_selrefs: 0xaf0
-  __DATA_CONST.__objc_protorefs: 0x130
+  __DATA_CONST.__objc_selrefs: 0xb10
+  __DATA_CONST.__objc_protorefs: 0x138
   __DATA_CONST.__objc_superrefs: 0x20
-  __DATA_CONST.__got: 0x5b8
-  __AUTH_CONST.__const: 0x72f8
-  __AUTH_CONST.__cfstring: 0x6a0
-  __AUTH_CONST.__objc_const: 0x4828
+  __DATA_CONST.__got: 0x5c8
+  __AUTH_CONST.__const: 0x7468
+  __AUTH_CONST.__cfstring: 0x6c0
+  __AUTH_CONST.__objc_const: 0x4880
   __AUTH_CONST.__auth_got: 0x1100
   __AUTH_CONST.__auth_ptr: 0x878
-  __AUTH.__objc_data: 0x2188
-  __AUTH.__data: 0x22f8
+  __AUTH.__objc_data: 0xd80
+  __AUTH.__data: 0x8c0
   __DATA.__objc_ivar: 0x1c
-  __DATA.__data: 0x2448
+  __DATA.__data: 0x24a8
   __DATA.__bss: 0x4b00
   __DATA.__common: 0x110
-  __DATA_DIRTY.__objc_data: 0x4f0
-  __DATA_DIRTY.__data: 0x930
+  __DATA_DIRTY.__objc_data: 0x1900
+  __DATA_DIRTY.__data: 0x2350
   __DATA_DIRTY.__bss: 0x380
   __DATA_DIRTY.__common: 0x50
   - /System/Library/Frameworks/Accounts.framework/Accounts

   - /usr/lib/swift/libswift_DarwinFoundation1.dylib
   - /usr/lib/swift/libswiftos.dylib
   - /usr/lib/swift/libswiftsimd.dylib
-  Functions: 3508
-  Symbols:   2098
-  CStrings:  624
+  Functions: 3547
+  Symbols:   2108
+  CStrings:  634
 
Symbols:
+ __OBJC_$_INSTANCE_METHODS_APSettingsManager(SearchAndSiriPrivate|ForAppProtectionUI|AppMigration)
+ __OBJC_$_PROTOCOL_INSTANCE_METHODS_APAuthAssertionObserving
+ __OBJC_$_PROTOCOL_METHOD_TYPES_APAuthAssertionObserving
+ __OBJC_$_PROTOCOL_REFS_APAuthAssertionObserving
+ __OBJC_LABEL_PROTOCOL_$_APAuthAssertionObserving
+ __OBJC_PROTOCOL_$_APAuthAssertionObserving
+ ___swift_closure_destructor.3Tm
+ ___swift_closure_destructor.50Tm
+ ___swift_closure_destructor.6Tm
+ _flat unique So24APAuthAssertionObserving_p
+ _symbolic Say______pG So24APAuthAssertionObservingP
- __OBJC_$_INSTANCE_METHODS_APSettingsManager(SearchAndSiriPrivate|ForAppProtectionUI)
CStrings:
+ "%s has no settings to migrate to %s"
+ "%s is already protected; only clearing the settings of %s"
+ "Cannot migrate the settings of a hidden application"
+ "auth assertion: %s was invalidated with error: %s"
+ "cannot migrate an application's settings to itself"
+ "cannot migrate settings to an application which is not installed"
+ "deallocating valid auth assertion %@; invalidating"
+ "errorPreventingMigratingSettings(from:to:)"
+ "invalidating already invalidated assertion with uuid: %@"
+ "migrateSettings(fromBundleIdentifier:toBundleIdentifier:completion:)"
+ "migrateSettings(fromBundleWithIdentifier:toBundleWithIdentifier:)"
+ "migrated settings from %s to %s"
+ "settings can only be migrated between applications"
- "auth assertion: %s was invalidated with error: %@"
- "deallocating valid auth assertion %@!"
- "invalidating already invalidated assertion with uuid: %s"
```
