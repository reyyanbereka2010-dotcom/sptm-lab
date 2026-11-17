## AVD.videodecoder

> `/System/Library/VideoDecoders/AVD.videodecoder`

```diff

-993.1.0.0.0
-  __TEXT.__text: 0x18f7dc
+995.0.0.0.0
+  __TEXT.__text: 0x18fbec
   __TEXT.__objc_methlist: 0x1fc
   __TEXT.__const: 0xc4cf
-  __TEXT.__oslogstring: 0x161a6
-  __TEXT.__cstring: 0x5625
+  __TEXT.__oslogstring: 0x164b3
+  __TEXT.__cstring: 0x5669
   __TEXT.__gcc_except_tab: 0xe74
   __TEXT.__unwind_info: 0x2098
   __TEXT.__objc_stubs: 0x0

   __AUTH_CONST.__objc_const: 0x6e0
   __AUTH_CONST.__weak_auth_got: 0x38
   __AUTH_CONST.__objc_intobj: 0x48
-  __AUTH_CONST.__auth_got: 0x8b8
+  __AUTH_CONST.__auth_got: 0x8c0
   __AUTH_CONST.__auth_ptr: 0x0
-  __AUTH.__objc_data: 0x50
   __DATA.__objc_ivar: 0x70
   __DATA.__common: 0x30
-  __DATA_DIRTY.__objc_data: 0x140
+  __DATA_DIRTY.__objc_data: 0x190
   __DATA_DIRTY.__data: 0x78
   __DATA_DIRTY.__bss: 0x50
   __DATA_DIRTY.__common: 0x18

   - /usr/lib/libSystem.B.dylib
   - /usr/lib/libc++.1.dylib
   - /usr/lib/libobjc.A.dylib
-  Functions: 4380
-  Symbols:   3657
-  CStrings:  2066
+  Functions: 4388
+  Symbols:   3658
+  CStrings:  2075
 
Symbols:
+ _arc4random_buf
CStrings:
+ "21:08:44"
+ "21:08:45"
+ "21:08:46"
+ "AppleAVD: ERROR: %{public}s(): AppleAVD_HEVCVideoDecoder ERROR: Could not enable multiview decoding\n"
+ "AppleAVD: ERROR: %{public}s(): calcLayersToDecodeFromDisplayLayersList ERROR: numLayersToDecode %d exceeds supported 2\n"
+ "AppleAVD: ERROR: %{public}s(): kVTDecompressionPropertyKey_RequestedMVHEVCVideoLayerIDs cannot be changed after decoding has started (frame# %d)\n"
+ "AppleAVD: ERROR: %{public}s(): kVTDecompressionPropertyKey_RequestedMVHEVCVideoLayerIDs error: invalid layer id at index %d\n"
+ "AppleAVD: ERROR: %{public}s(): kVTDecompressionPropertyKey_RequestedMVHEVCVideoLayerIDs error: videoLayerID %d not declared in VPS at index %d\n"
+ "AppleAVD: ERROR: %{public}s(): kVTDecompressionPropertyKey_RequestedMVHEVCVideoLayerIDs error: videoLayerID %d out of range [0, %d) at index %d\n"
+ "Oct 13 2026"
+ "calcLayersToDecodeFromDisplayLayersList"
+ "m_avc_max_slices"
+ "too many slices!"
- "21:36:59"
- "21:37:00"
- "AVC_MAX_SLICES"
- "Aug 13 2026"
```
