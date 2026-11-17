## WritingToolsUI

> `/System/Library/PrivateFrameworks/WritingToolsUI.framework/WritingToolsUI`

```diff

-151.1.9.0.0
-  __TEXT.__text: 0x6d61c
-  __TEXT.__objc_methlist: 0x4dcc
-  __TEXT.__const: 0x30b4
-  __TEXT.__cstring: 0x3777
-  __TEXT.__oslogstring: 0x21ed
-  __TEXT.__gcc_except_tab: 0xdc8
+151.1.11.100.0
+  __TEXT.__text: 0x6f0e8
+  __TEXT.__objc_methlist: 0x4e1c
+  __TEXT.__const: 0x30d4
+  __TEXT.__cstring: 0x3797
+  __TEXT.__oslogstring: 0x23fd
+  __TEXT.__gcc_except_tab: 0xe24
   __TEXT.__dlopen_cstrs: 0xb4
-  __TEXT.__swift5_typeref: 0xde2c
-  __TEXT.__swift5_capture: 0x45c
+  __TEXT.__swift5_typeref: 0xdf52
+  __TEXT.__swift5_capture: 0x47c
   __TEXT.__swift5_reflstr: 0xe7c
   __TEXT.__swift5_assocty: 0x290
   __TEXT.__constg_swiftt: 0x1004

   __TEXT.__swift_as_ret: 0x1c
   __TEXT.__swift_as_cont: 0x20
   __TEXT.__swift5_protos: 0x4
-  __TEXT.__unwind_info: 0x1d08
+  __TEXT.__unwind_info: 0x1d68
   __TEXT.__eh_frame: 0x8c8
   __TEXT.__objc_stubs: 0x0
   __TEXT.__auth_stubs: 0x0
   __TEXT.__objc_classname: 0x0
   __TEXT.__objc_methname: 0x0
   __TEXT.__objc_methtype: 0x0
-  __DATA_CONST.__const: 0xe48
+  __DATA_CONST.__const: 0xeb8
   __DATA_CONST.__objc_classlist: 0x178
-  __DATA_CONST.__objc_catlist: 0x28
+  __DATA_CONST.__objc_catlist: 0x30
   __DATA_CONST.__objc_protolist: 0xf8
   __DATA_CONST.__objc_imageinfo: 0x8
-  __DATA_CONST.__objc_selrefs: 0x3180
+  __DATA_CONST.__objc_selrefs: 0x31e0
   __DATA_CONST.__objc_protorefs: 0x10
   __DATA_CONST.__objc_superrefs: 0xd0
   __DATA_CONST.__objc_arraydata: 0x70
-  __DATA_CONST.__got: 0xa48
-  __AUTH_CONST.__const: 0x2108
+  __DATA_CONST.__got: 0xa70
+  __AUTH_CONST.__const: 0x2198
   __AUTH_CONST.__cfstring: 0xfe0
-  __AUTH_CONST.__objc_const: 0x6a28
+  __AUTH_CONST.__objc_const: 0x6a98
   __AUTH_CONST.__objc_intobj: 0x588
   __AUTH_CONST.__objc_doubleobj: 0x70
   __AUTH_CONST.__objc_arrayobj: 0x60
-  __AUTH_CONST.__auth_got: 0xf60
+  __AUTH_CONST.__auth_got: 0xf70
   __AUTH_CONST.__auth_ptr: 0x980
   __AUTH.__objc_data: 0x14d0
   __AUTH.__data: 0x900
-  __DATA.__objc_ivar: 0x390
-  __DATA.__data: 0x1ef0
+  __DATA.__objc_ivar: 0x394
+  __DATA.__data: 0x1f60
   __DATA.__bss: 0x3510
   __DATA.__common: 0x120
   __DATA_DIRTY.__objc_data: 0xf0

   - /usr/lib/swift/libswift_Concurrency.dylib
   - /usr/lib/swift/libswiftos.dylib
   - /usr/lib/swift/libswiftsimd.dylib
-  Functions: 3035
-  Symbols:   3227
-  CStrings:  562
+  Functions: 3064
+  Symbols:   3253
+  CStrings:  572
 
Symbols:
+ -[NSUndoManager(WTTurnTracking) wt_registerTurnWithHandler:]
+ -[NSUndoManager(WTTurnTracking) wt_registerUndoIfPossibleWithTarget:handler:]
+ -[WTWritingToolsController _reconcileCountsForTurnUndone:]
+ -[WTWritingToolsController _registerUndoTrackingTurnOnUndoManager:]
+ -[WTWritingToolsController setUndoTrackingUnavailable:]
+ -[WTWritingToolsController undoTrackingUnavailable]
+ GCC_except_table125
+ GCC_except_table131
+ GCC_except_table168
+ GCC_except_table184
+ GCC_except_table187
+ GCC_except_table231
+ GCC_except_table238
+ GCC_except_table240
+ GCC_except_table242
+ GCC_except_table50
+ GCC_except_table76
+ GCC_except_table78
+ GCC_except_table86
+ _NSInternalInconsistencyException
+ _OBJC_CLASS_$_NSUndoManager
+ _OBJC_IVAR_$_WTWritingToolsController._undoTrackingUnavailable
+ __OBJC_$_CATEGORY_INSTANCE_METHODS_NSUndoManager_$_WTTurnTracking
+ __OBJC_$_CATEGORY_NSUndoManager_$_WTTurnTracking
+ ___48-[WTWritingToolsController beginTextPlaceholder]_block_invoke
+ ___60-[NSUndoManager(WTTurnTracking) wt_registerTurnWithHandler:]_block_invoke
+ ___62-[WTMainPopoverViewController setFeedbackHiddenDetentEnabled:]_block_invoke
+ ___65-[WTWritingToolsController didBeginWritingToolsSession:contexts:]_block_invoke
+ ___67-[WTWritingToolsController _registerUndoTrackingTurnOnUndoManager:]_block_invoke
+ ___block_descriptor_32_e8_v16?08l
+ ___block_descriptor_40_e8_32bs_e23_v16?0"NSUndoManager"8ls32l8
+ ___block_descriptor_40_e8_32w_e8_v12?0B8lw32l8
+ _objc_exception_rethrow
+ _symbolic ___________y_____yABy_____y_____y_____y__________GG______Qo______G_AIQo______y_____GGAAt 7SwiftUI6SpacerV AA15ModifiedContentV AA4ViewPAAE11buttonStyleyQrqd__AA015PrimitiveButtonH0Rd__lFQO AgAEAHyQrqd__AaIRd__lFQO AA0J0V AA5LabelV AA4TextV AA5ImageV AA010BorderlessjH0V 012WritingToolsB0011ContextMenukH8Modifier33_307A59342D234FEA7D5506526C741E19LLV AA011_ForegroundhS0V AA5ColorV
+ _symbolic _____y_____G 7SwiftUI6ButtonV AA5ImageV
+ _symbolic _____y___________y___________y_____yAEy_____y_____y_____y__________GG______Qo______G_ALQo______y_____GGADQPGG 7SwiftUI13_VariadicViewO4TreeV AA13_HStackLayoutV AA12TupleContentV AA6SpacerV AA08ModifiedI0V AA0D0PAAE11buttonStyleyQrqd__AA015PrimitiveButtonM0Rd__lFQO AoAEAPyQrqd__AaQRd__lFQO AA0O0V AA5LabelV AA4TextV AA5ImageV AA010BorderlessoM0V 012WritingToolsB0011ContextMenupM8Modifier33_307A59342D234FEA7D5506526C741E19LLV AA011_ForegroundmX0V AA5ColorV
+ _symbolic _____y_____yAAy_____y_____y_____y__________GG______Qo______G_AHQo______y_____GG 7SwiftUI15ModifiedContentV AA4ViewPAAE11buttonStyleyQrqd__AA015PrimitiveButtonG0Rd__lFQO AeAEAFyQrqd__AaGRd__lFQO AA0I0V AA5LabelV AA4TextV AA5ImageV AA010BorderlessiG0V 012WritingToolsB0011ContextMenujG8Modifier33_307A59342D234FEA7D5506526C741E19LLV AA011_ForegroundgR0V AA5ColorV
- GCC_except_table120
- GCC_except_table126
- GCC_except_table163
- GCC_except_table179
- GCC_except_table182
- GCC_except_table226
- GCC_except_table233
- GCC_except_table235
- GCC_except_table237
- GCC_except_table74
- GCC_except_table82
CStrings:
+ "_registerUndoTrackingTurnOnUndoManager: %@"
+ "cancel-undo action fired for Proofread review: hasPendingSuggestions=%s"
+ "cancel-undo action fired for the generating placeholder"
+ "registering cancel-undo action for pending Proofread review on undoManager=%@"
+ "registering cancel-undo action for the generating placeholder on undoManager=%@"
+ "undo manager rejected the turn marker; reconciling counts directly in -undo/-redo"
+ "undo tracking turn fired: isUndo=%s"
+ "undo tracking turn reconciled: remainingUndoCount=%lu remainingRedoCount=%lu"
+ "v16@?0@\"NSUndoManager\"8"
+ "v16@?0@8"
```
