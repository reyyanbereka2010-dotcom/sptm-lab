## AVFAudio

> `/System/Library/Frameworks/AVFAudio.framework/AVFAudio`

```diff

-794.303.0.0.0
-  __TEXT.__text: 0x1143bc
+794.210.0.0.0
+  __TEXT.__text: 0x114398
   __TEXT.__realtime: 0x1d20
   __TEXT.__objc_methlist: 0x5b2c
   __TEXT.__dlopen_cstrs: 0xa9

   __DATA_CONST.__got: 0x6b8
   __AUTH_CONST.__const: 0x7018
   __AUTH_CONST.__cfstring: 0x3920
-  __AUTH_CONST.__objc_const: 0x8bb8
+  __AUTH_CONST.__objc_const: 0x8b98
   __AUTH_CONST.__weak_auth_got: 0x38
   __AUTH_CONST.__objc_intobj: 0x78
   __AUTH_CONST.__objc_dictobj: 0x258
   __AUTH_CONST.__auth_got: 0x1248
   __AUTH_CONST.__auth_ptr: 0xa8
-  __DATA.__objc_ivar: 0x448
+  __DATA.__objc_ivar: 0x444
   __DATA.__data: 0x930
   __DATA.__bss: 0x790
   __DATA_DIRTY.__objc_data: 0x2030

   - /usr/lib/swift/libswiftos.dylib
   - /usr/lib/swift/libswiftsimd.dylib
   Functions: 4137
-  Symbols:   8068
+  Symbols:   8067
   CStrings:  3377
 
Symbols:
+ __ZL25LocalPlayerHandleCallbackP13AVAudioPlayerjmPKv
- _OBJC_IVAR_$_AudioPlayerImpl._weakSelf
- __ZL25LocalPlayerHandleCallbackP15AudioPlayerImpljmPKv
Functions:
~ -[AudioPlayerImpl dealloc] : 364 -> 352
~ -[AVAudioPlayer(AVAudioPlayerPriv) initBase] : 668 -> 656
~ -[AVAudioPlayer(AVAudioPlayerPriv) handleInterruption:] : 520 -> 524
~ sub_1c1b50a18 -> sub_1c1257a04 : 64 -> 56
~ sub_1c1b50a58 -> sub_1c1257a3c : 100 -> 92
```
