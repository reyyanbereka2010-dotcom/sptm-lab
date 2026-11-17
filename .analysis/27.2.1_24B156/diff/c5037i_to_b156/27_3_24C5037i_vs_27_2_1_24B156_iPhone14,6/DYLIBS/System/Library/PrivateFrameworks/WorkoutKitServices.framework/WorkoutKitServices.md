## WorkoutKitServices

> `/System/Library/PrivateFrameworks/WorkoutKitServices.framework/WorkoutKitServices`

```diff

-2027.2.25.0.0
-  __TEXT.__text: 0x32ec
+2027.1.63.0.0
+  __TEXT.__text: 0x57e0
   __TEXT.__objc_methlist: 0x218
-  __TEXT.__const: 0x50
+  __TEXT.__const: 0x48
+  __TEXT.__gcc_except_tab: 0x34
   __TEXT.__cstring: 0x212
-  __TEXT.__gcc_except_tab: 0x28
-  __TEXT.__unwind_info: 0x178
+  __TEXT.__unwind_info: 0xf8
   __TEXT.__objc_stubs: 0x0
   __TEXT.__auth_stubs: 0x0
   __TEXT.__objc_classname: 0x0

   __DATA_CONST.__objc_selrefs: 0x118
   __DATA_CONST.__objc_protorefs: 0x8
   __DATA_CONST.__objc_superrefs: 0x8
-  __DATA_CONST.__got: 0x50
+  __DATA_CONST.__got: 0x60
   __AUTH_CONST.__cfstring: 0x100
   __AUTH_CONST.__objc_const: 0x148
   __AUTH_CONST.__auth_got: 0x0

   - /System/Library/Frameworks/Foundation.framework/Foundation
   - /usr/lib/libSystem.B.dylib
   - /usr/lib/libobjc.A.dylib
-  Functions: 79
-  Symbols:   157
+  Functions: 80
+  Symbols:   145
   CStrings:  17
 
Symbols:
+ __WorkoutKitErrorForXPCConnection
+ _objc_retainAutoreleasedReturnValue
+ _objc_storeStrong
- _objc_claimAutoreleasedReturnValue
- _objc_release_x19
- _objc_release_x20
- _objc_release_x21
- _objc_release_x22
- _objc_release_x23
- _objc_release_x24
- _objc_release_x8
- _objc_retain_x19
- _objc_retain_x2
- _objc_retain_x20
- _objc_retain_x21
- _objc_retain_x22
- _objc_retain_x4
- _objc_retain_x8
Functions:
~ +[WorkoutKitXPCServiceHelper sharedInstance] : 52 -> 72
~ -[WorkoutKitXPCServiceHelper _init] : 56 -> 152
~ -[WorkoutKitXPCServiceHelper presentWorkoutCompositionData:completion:] : 308 -> 504
~ ___71-[WorkoutKitXPCServiceHelper presentWorkoutCompositionData:completion:]_block_invoke : 188 -> 336
~ ___71-[WorkoutKitXPCServiceHelper presentWorkoutCompositionData:completion:]_block_invoke_2 : 128 -> 160
~ ___71-[WorkoutKitXPCServiceHelper presentWorkoutCompositionData:completion:]_block_invoke_3 : 24 -> 112
~ __WorkoutKitConnectWithBlock : 500 -> 776
~ -[WorkoutKitXPCServiceHelper presentWorkoutConfigurationData:completion:] : 4 -> 136
~ -[WorkoutKitXPCServiceHelper openWorkoutAppWithWorkoutPlanData:completion:] : 12 -> 144
~ -[WorkoutKitXPCServiceHelper openWorkoutAppWithWorkoutPlanData:autostartWorkoutPlan:completion:] : 316 -> 528
~ ___96-[WorkoutKitXPCServiceHelper openWorkoutAppWithWorkoutPlanData:autostartWorkoutPlan:completion:]_block_invoke : 204 -> 352
~ ___96-[WorkoutKitXPCServiceHelper openWorkoutAppWithWorkoutPlanData:autostartWorkoutPlan:completion:]_block_invoke_2 : 128 -> 160
~ ___96-[WorkoutKitXPCServiceHelper openWorkoutAppWithWorkoutPlanData:autostartWorkoutPlan:completion:]_block_invoke_3 : 24 -> 112
~ -[WorkoutKitXPCServiceHelper openWorkoutAppWithWorkoutCompositionData:completion:] : 308 -> 504
~ ___82-[WorkoutKitXPCServiceHelper openWorkoutAppWithWorkoutCompositionData:completion:]_block_invoke : 188 -> 336
~ ___82-[WorkoutKitXPCServiceHelper openWorkoutAppWithWorkoutCompositionData:completion:]_block_invoke_2 : 128 -> 160
~ ___82-[WorkoutKitXPCServiceHelper openWorkoutAppWithWorkoutCompositionData:completion:]_block_invoke_3 : 24 -> 112
~ -[WorkoutKitXPCServiceHelper openWorkoutAppWithMirroredStartData:completion:] : 308 -> 504
~ ___77-[WorkoutKitXPCServiceHelper openWorkoutAppWithMirroredStartData:completion:]_block_invoke : 188 -> 336
~ ___77-[WorkoutKitXPCServiceHelper openWorkoutAppWithMirroredStartData:completion:]_block_invoke_2 : 128 -> 160
~ ___77-[WorkoutKitXPCServiceHelper openWorkoutAppWithMirroredStartData:completion:]_block_invoke_3 : 24 -> 112
~ -[WorkoutKitXPCServiceHelper openWorkoutAppWithActivityType:autostart:completion:] : 288 -> 444
~ ___82-[WorkoutKitXPCServiceHelper openWorkoutAppWithActivityType:autostart:completion:]_block_invoke : 204 -> 352
~ ___82-[WorkoutKitXPCServiceHelper openWorkoutAppWithActivityType:autostart:completion:]_block_invoke_2 : 140 -> 180
~ ___82-[WorkoutKitXPCServiceHelper openWorkoutAppWithActivityType:autostart:completion:]_block_invoke_3 : 24 -> 108
~ -[WorkoutKitXPCServiceHelper endActiveWorkoutPlanWithIdentifier:completion:] : 308 -> 504
~ ___76-[WorkoutKitXPCServiceHelper endActiveWorkoutPlanWithIdentifier:completion:]_block_invoke : 188 -> 336
~ ___76-[WorkoutKitXPCServiceHelper endActiveWorkoutPlanWithIdentifier:completion:]_block_invoke_2 : 128 -> 160
~ ___76-[WorkoutKitXPCServiceHelper endActiveWorkoutPlanWithIdentifier:completion:]_block_invoke_3 : 24 -> 112
~ -[WorkoutKitXPCServiceHelper saveWorkoutCompositionData:completion:] : 308 -> 504
~ ___68-[WorkoutKitXPCServiceHelper saveWorkoutCompositionData:completion:]_block_invoke : 188 -> 336
~ ___68-[WorkoutKitXPCServiceHelper saveWorkoutCompositionData:completion:]_block_invoke_2 : 128 -> 160
~ ___68-[WorkoutKitXPCServiceHelper saveWorkoutCompositionData:completion:]_block_invoke_3 : 24 -> 112
~ -[WorkoutKitXPCServiceHelper addScheduledWorkouts:sourceBundleId:completion:] : 348 -> 584
~ ___77-[WorkoutKitXPCServiceHelper addScheduledWorkouts:sourceBundleId:completion:]_block_invoke : 204 -> 348
~ ___77-[WorkoutKitXPCServiceHelper addScheduledWorkouts:sourceBundleId:completion:]_block_invoke_2 : 128 -> 160
~ ___77-[WorkoutKitXPCServiceHelper addScheduledWorkouts:sourceBundleId:completion:]_block_invoke_3 : 24 -> 112
~ -[WorkoutKitXPCServiceHelper removeScheduledWorkouts:sourceBundleId:completion:] : 348 -> 584
~ ___80-[WorkoutKitXPCServiceHelper removeScheduledWorkouts:sourceBundleId:completion:]_block_invoke : 204 -> 348
~ ___80-[WorkoutKitXPCServiceHelper removeScheduledWorkouts:sourceBundleId:completion:]_block_invoke_2 : 128 -> 160
~ ___80-[WorkoutKitXPCServiceHelper removeScheduledWorkouts:sourceBundleId:completion:]_block_invoke_3 : 24 -> 112
~ -[WorkoutKitXPCServiceHelper storeScheduledWorkoutCompositions:sourceBundleId:completion:] : 348 -> 584
~ ___90-[WorkoutKitXPCServiceHelper storeScheduledWorkoutCompositions:sourceBundleId:completion:]_block_invoke : 204 -> 348
~ ___90-[WorkoutKitXPCServiceHelper storeScheduledWorkoutCompositions:sourceBundleId:completion:]_block_invoke_2 : 128 -> 160
~ ___90-[WorkoutKitXPCServiceHelper storeScheduledWorkoutCompositions:sourceBundleId:completion:]_block_invoke_3 : 24 -> 112
~ -[WorkoutKitXPCServiceHelper retrieveScheduledWorkoutCompositionsForSourceBundleId:completion:] : 308 -> 520
~ ___95-[WorkoutKitXPCServiceHelper retrieveScheduledWorkoutCompositionsForSourceBundleId:completion:]_block_invoke : 188 -> 336
~ ___95-[WorkoutKitXPCServiceHelper retrieveScheduledWorkoutCompositionsForSourceBundleId:completion:]_block_invoke_2 : 140 -> 180
~ ___95-[WorkoutKitXPCServiceHelper retrieveScheduledWorkoutCompositionsForSourceBundleId:completion:]_block_invoke_3 : 24 -> 108
~ -[WorkoutKitXPCServiceHelper deleteScheduledWorkoutCompositionsForSourceBundleId:completion:] : 308 -> 520
~ ___93-[WorkoutKitXPCServiceHelper deleteScheduledWorkoutCompositionsForSourceBundleId:completion:]_block_invoke : 188 -> 336
~ ___93-[WorkoutKitXPCServiceHelper deleteScheduledWorkoutCompositionsForSourceBundleId:completion:]_block_invoke_2 : 128 -> 160
~ ___93-[WorkoutKitXPCServiceHelper deleteScheduledWorkoutCompositionsForSourceBundleId:completion:]_block_invoke_3 : 24 -> 112
~ -[WorkoutKitXPCServiceHelper retrieveWorkoutCompositionFromWorkout:completion:] : 308 -> 504
~ ___79-[WorkoutKitXPCServiceHelper retrieveWorkoutCompositionFromWorkout:completion:]_block_invoke : 188 -> 336
~ ___79-[WorkoutKitXPCServiceHelper retrieveWorkoutCompositionFromWorkout:completion:]_block_invoke_2 : 140 -> 180
~ ___79-[WorkoutKitXPCServiceHelper retrieveWorkoutCompositionFromWorkout:completion:]_block_invoke_3 : 24 -> 108
~ -[WorkoutKitXPCServiceHelper retrieveWorkoutCompositionFromWorkoutUUID:completion:] : 308 -> 504
~ ___83-[WorkoutKitXPCServiceHelper retrieveWorkoutCompositionFromWorkoutUUID:completion:]_block_invoke : 188 -> 336
~ ___83-[WorkoutKitXPCServiceHelper retrieveWorkoutCompositionFromWorkoutUUID:completion:]_block_invoke_2 : 140 -> 180
~ ___83-[WorkoutKitXPCServiceHelper retrieveWorkoutCompositionFromWorkoutUUID:completion:]_block_invoke_3 : 24 -> 108
~ -[WorkoutKitXPCServiceHelper retrieveAuthorizationStateForBundleId:completion:] : 308 -> 504
~ ___79-[WorkoutKitXPCServiceHelper retrieveAuthorizationStateForBundleId:completion:]_block_invoke : 188 -> 336
~ ___79-[WorkoutKitXPCServiceHelper retrieveAuthorizationStateForBundleId:completion:]_block_invoke_2 : 140 -> 180
~ ___79-[WorkoutKitXPCServiceHelper retrieveAuthorizationStateForBundleId:completion:]_block_invoke_3 : 24 -> 108
~ -[WorkoutKitXPCServiceHelper requestAuthorizationForBundleId:completion:] : 308 -> 504
~ ___73-[WorkoutKitXPCServiceHelper requestAuthorizationForBundleId:completion:]_block_invoke : 188 -> 336
~ ___73-[WorkoutKitXPCServiceHelper requestAuthorizationForBundleId:completion:]_block_invoke_2 : 140 -> 180
~ ___73-[WorkoutKitXPCServiceHelper requestAuthorizationForBundleId:completion:]_block_invoke_3 : 24 -> 108
~ -[WorkoutKitXPCServiceHelper setAuthorizationState:forBundleId:completion:] : 348 -> 584
~ ___75-[WorkoutKitXPCServiceHelper setAuthorizationState:forBundleId:completion:]_block_invoke : 204 -> 348
~ ___75-[WorkoutKitXPCServiceHelper setAuthorizationState:forBundleId:completion:]_block_invoke_2 : 128 -> 160
~ ___75-[WorkoutKitXPCServiceHelper setAuthorizationState:forBundleId:completion:]_block_invoke_3 : 24 -> 112
~ -[WorkoutKitXPCServiceHelper handleUninstalledAppIds:completion:] : 308 -> 504
~ ___65-[WorkoutKitXPCServiceHelper handleUninstalledAppIds:completion:]_block_invoke : 188 -> 336
~ ___65-[WorkoutKitXPCServiceHelper handleUninstalledAppIds:completion:]_block_invoke_2 : 128 -> 160
~ ___65-[WorkoutKitXPCServiceHelper handleUninstalledAppIds:completion:]_block_invoke_3 : 24 -> 112
~ ____WorkoutKitConnectWithBlock_block_invoke : 64 -> 72
~ ____WorkoutKitConnectWithBlock_block_invoke_2 : 368 -> 132
```
