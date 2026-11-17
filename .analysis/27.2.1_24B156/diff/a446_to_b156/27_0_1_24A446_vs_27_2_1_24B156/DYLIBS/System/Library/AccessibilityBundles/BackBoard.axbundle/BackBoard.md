## BackBoard

> `/System/Library/AccessibilityBundles/BackBoard.axbundle/BackBoard`

```diff

-3048.0.0.0.0
-  __TEXT.__text: 0x281ec
-  __TEXT.__objc_methlist: 0x232c
+3050.3.8.0.0
+  __TEXT.__text: 0x28ca0
+  __TEXT.__objc_methlist: 0x2364
   __TEXT.__dlopen_cstrs: 0x2d9
-  __TEXT.__const: 0x500
-  __TEXT.__cstring: 0x2369
-  __TEXT.__oslogstring: 0x1fc0
-  __TEXT.__constg_swiftt: 0x2e0
-  __TEXT.__swift5_typeref: 0x17e
+  __TEXT.__const: 0x520
+  __TEXT.__cstring: 0x23da
+  __TEXT.__oslogstring: 0x246d
+  __TEXT.__constg_swiftt: 0x2e8
+  __TEXT.__swift5_typeref: 0x18a
   __TEXT.__swift5_reflstr: 0x115
   __TEXT.__swift5_fieldmd: 0x108
   __TEXT.__swift5_builtin: 0x28

   __TEXT.__swift_as_entry: 0x18
   __TEXT.__swift_as_ret: 0x14
   __TEXT.__swift_as_cont: 0x18
-  __TEXT.__gcc_except_tab: 0x698
-  __TEXT.__unwind_info: 0xd10
+  __TEXT.__gcc_except_tab: 0x5b8
+  __TEXT.__unwind_info: 0xcf8
   __TEXT.__eh_frame: 0x218
   __TEXT.__objc_stubs: 0x0
   __TEXT.__auth_stubs: 0x0

   __DATA_CONST.__objc_catlist: 0x8
   __DATA_CONST.__objc_protolist: 0x50
   __DATA_CONST.__objc_imageinfo: 0x8
-  __DATA_CONST.__objc_selrefs: 0x1c08
+  __DATA_CONST.__objc_selrefs: 0x1c18
   __DATA_CONST.__objc_protorefs: 0x18
   __DATA_CONST.__objc_superrefs: 0xc0
   __DATA_CONST.__objc_arraydata: 0x80
   __DATA_CONST.__got: 0x6a8
-  __AUTH_CONST.__const: 0xfc0
-  __AUTH_CONST.__cfstring: 0x1da0
-  __AUTH_CONST.__objc_const: 0x3098
+  __AUTH_CONST.__const: 0x1000
+  __AUTH_CONST.__cfstring: 0x1e20
+  __AUTH_CONST.__objc_const: 0x30b8
   __AUTH_CONST.__objc_intobj: 0x1c8
   __AUTH_CONST.__objc_doubleobj: 0x20
   __AUTH_CONST.__objc_dictobj: 0xa0
   __AUTH_CONST.__objc_arrayobj: 0x48
-  __AUTH_CONST.__auth_got: 0xc68
+  __AUTH_CONST.__auth_got: 0xcb0
   __AUTH_CONST.__auth_ptr: 0x0
   __AUTH.__objc_data: 0x260
   __DATA.__objc_ivar: 0x160
-  __DATA.__data: 0x3b8
-  __DATA.__bss: 0x510
-  __DATA_DIRTY.__objc_data: 0xdd8
+  __DATA.__data: 0x3c8
+  __DATA.__bss: 0x518
+  __DATA_DIRTY.__objc_data: 0xde0
   __DATA_DIRTY.__data: 0x138
-  __DATA_DIRTY.__bss: 0x208
+  __DATA_DIRTY.__bss: 0x218
   __DATA_DIRTY.__common: 0x20
   - /System/Library/Frameworks/CoreFoundation.framework/CoreFoundation
   - /System/Library/Frameworks/CoreGraphics.framework/CoreGraphics

   - /usr/lib/swift/libswift_Concurrency.dylib
   - /usr/lib/swift/libswiftos.dylib
   - /usr/lib/swift/libswiftsimd.dylib
-  Functions: 1027
-  Symbols:   2106
-  CStrings:  492
+  Functions: 1039
+  Symbols:   2112
+  CStrings:  508
 
Symbols:
+ -[AXBDisplayFilterManager _reconcileGrayscaleCacheWithColorFilters]
+ -[AXBDisplayWakeManager _setupBuddyCompletionMonitoring]
+ -[AXBDisplayWakeManager _suppressAccessibilityHelpBannerIfFeatureEnabledDuringSetup]
+ GCC_except_table241
+ GCC_except_table260
+ GCC_except_table303
+ GCC_except_table347
+ GCC_except_table349
+ GCC_except_table399
+ GCC_except_table404
+ GCC_except_table420
+ GCC_except_table428
+ GCC_except_table464
+ GCC_except_table482
+ GCC_except_table533
+ GCC_except_table579
+ GCC_except_table608
+ GCC_except_table628
+ GCC_except_table641
+ GCC_except_table653
+ GCC_except_table686
+ GCC_except_table724
+ GCC_except_table738
+ GCC_except_table812
+ _AXBCaseAccommodationsEnabled.onceToken
+ _AXDeviceIsViridian
+ _CFPreferencesGetAppBooleanValue
+ _MADisplayFilterPrefGetType
+ _MADisplayFilterPrefSetCategoryEnabled
+ _MADisplayFilterPrefSetType
+ __AXSUpdateGrayscaleEnabledCache
+ __PROPERTIES_AXBBackTapSettingsMonitor
+ ___AXBCaseAccommodationsEnabled_block_invoke
+ ___AXBCaseAccommodationsEnabled_block_invoke_2
+ __buddySetupDidComplete
+ _sAXBCaseAccommodationsEnabled
+ _symbolic _____Sg_ABt 26AccessibilitySharedSupport0A6ActionO
- GCC_except_table229
- GCC_except_table23
- GCC_except_table237
- GCC_except_table245
- GCC_except_table247
- GCC_except_table256
- GCC_except_table257
- GCC_except_table300
- GCC_except_table33
- GCC_except_table344
- GCC_except_table346
- GCC_except_table35
- GCC_except_table36
- GCC_except_table37
- GCC_except_table396
- GCC_except_table401
- GCC_except_table417
- GCC_except_table425
- GCC_except_table461
- GCC_except_table479
- GCC_except_table530
- GCC_except_table576
- GCC_except_table605
- GCC_except_table622
- GCC_except_table635
- GCC_except_table647
- GCC_except_table680
- GCC_except_table718
- GCC_except_table732
- GCC_except_table806
- _OBJC_CLASS_$_AXVoiceOverServer
CStrings:
+ "%@-colorfilter-toggle-testing"
+ "Accessibility feature was enabled during device setup, help banner will not be shown: VoiceOver=%{BOOL}d, SwitchControl=%{BOOL}d, TouchAccommodations=%{BOOL}d"
+ "Buddy running: %{BOOL}d (Buddy pid: %d, setup complete: %{BOOL}d)"
+ "Denying request to set Guided Access enabled=%i: no bundle identifier for sender pid %d (process is gone, or is not bundled)."
+ "Device setup is in progress, not showing accessibility help banner"
+ "EdgeSwipeBandExpansionEnabled"
+ "Home click controller init: setup complete: %{BOOL}d, triple click options: %@"
+ "Home click controller transition %d %d %d (was %d %d %d), triple click options: %@"
+ "Home click controller transition deferred, setup is not complete yet. Retrying in 2s"
+ "Received request to set Guided Access enabled=%i from %{public}@ (pid %d), but GAXBackboard was nil."
+ "Removing Buddy triple click option left behind after setup completed"
+ "Updating Buddy VoiceOver status: requires Buddy triple click: %{BOOL}d, triple click options: %@, VoiceOver: %{BOOL}d"
+ "_appTransition entry: buddy=%{BOOL}d setupComplete=%{BOOL}d loginUI=%{BOOL}d setupAdj=%{BOOL}d checkerBoardScenario=%{BOOL}d voEnabled=%{BOOL}d"
+ "_startVoiceOverSequence: VO already enabled, toggling"
+ "_startVoiceOverSequence: voEnabled=%{BOOL}d checkerBoardScenario=%{BOOL}d buddy=%{BOOL}d"
+ "_toggleVoiceOver entry: voEnabled(before)=%{BOOL}d usageConfirmed=%{BOOL}d"
+ "com.apple.backboardd"
+ "com.apple.purplebuddy.setupdone"
- "Home click controller transition %d %d %d"
- "Received request to set Guided Access enabled=%i, but GAXBackboard was nil."
```
