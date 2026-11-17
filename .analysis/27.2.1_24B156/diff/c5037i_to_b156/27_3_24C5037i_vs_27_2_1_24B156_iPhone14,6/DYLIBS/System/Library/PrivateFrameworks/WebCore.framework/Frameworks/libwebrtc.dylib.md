## libwebrtc.dylib

> `/System/Library/PrivateFrameworks/WebCore.framework/Frameworks/libwebrtc.dylib`

```diff

-626.1.12.10.3
-  __TEXT.__text: 0xab57b0
+625.2.8.10.7
+  __TEXT.__text: 0xab5804
   __TEXT.__objc_methlist: 0x14cc
   __TEXT.__const: 0xa6ff8
   __TEXT.__cstring: 0x56a7a

   __AUTH_CONST.__weak_auth_got: 0x48
   __AUTH_CONST.__objc_intobj: 0x78
   __AUTH_CONST.__objc_dictobj: 0xa0
-  __AUTH_CONST.__auth_got: 0xa20
+  __AUTH_CONST.__auth_got: 0xa18
   __AUTH_CONST.__auth_ptr: 0x0
   __AUTH.__thread_vars: 0x48
   __AUTH.__thread_bss: 0x18

   - /usr/lib/libc++.1.dylib
   - /usr/lib/libobjc.A.dylib
   Functions: 18614
-  Symbols:   23843
+  Symbols:   23842
   CStrings:  9154
 
Symbols:
+ _srtp_crypto_alloc
- _srtp_crypto_alloc_typed
- _strdup
Functions:
~ __ZN6webrtc25DtlsTransportInternalImpl18CompleteDtlsInStunEb : 284 -> 416
~ __ZN6webrtc16make_ref_countedINS_10I010BufferEJRiS2_S2_iiELPS1_0EEENS_13scoped_refptrIT_EEDpOT0_ : 444 -> 452
~ __ZN6webrtc10I420BufferC2Eii : 288 -> 296
~ __ZN6webrtc16make_ref_countedINS_10I420BufferEJRiS2_ELPS1_0EEENS_13scoped_refptrIT_EEDpOT0_ : 432 -> 440
~ __ZN6webrtc16make_ref_countedINS_10I420BufferEJRiS2_S2_S2_S2_ELPS1_0EEENS_13scoped_refptrIT_EEDpOT0_ : 448 -> 456
~ __ZN6webrtc16make_ref_countedINS_10I422BufferEJRiS2_ELPS1_0EEENS_13scoped_refptrIT_EEDpOT0_ : 412 -> 420
~ __ZN6webrtc16make_ref_countedINS_10I444BufferEJRiS2_ELPS1_0EEENS_13scoped_refptrIT_EEDpOT0_ : 392 -> 400
~ __ZN6webrtc16make_ref_countedINS_10NV12BufferEJRiS2_ELPS1_0EEENS_13scoped_refptrIT_EEDpOT0_ : 428 -> 436
~ _WebRtcOpus_EncoderCreate : 344 -> 336
~ _WebRtcOpus_MultistreamEncoderCreate : 376 -> 368
~ _WebRtcOpus_DecoderCreate : 320 -> 312
~ _WebRtcOpus_MultistreamDecoderCreate : 324 -> 316
~ __ZN4absl22internal_any_invocable12LocalInvokerILb0EvRZN6webrtc8TurnPort18ResolveTurnAddressERKNS2_13SocketAddressEE3$_0JEEET0_PNS0_15TypeErasedStateEDpNS0_18ForwardedParameterIT2_E4typeE : 964 -> 888
~ __ZN4bssl21x509_verify_signatureEPK13X509_algor_stPK14asn1_string_stNS_4SpanIKhLm18446744073709551615EEEP11evp_pkey_st : 452 -> 468
~ _CRYPTO_chacha_20 : 384 -> 352
~ __ZN4bssl14ERR_save_stateEv : 480 -> 560
~ __ZN4bssl17ERR_restore_stateEPKNS_17err_save_state_stE : 392 -> 460
~ __ZL13we_are_forkedv : 32 -> 44
~ __ZN4bsslL25tls_seal_align_prefix_lenEPKNS_7SSLImplE : 184 -> 216
~ __ZN4bssl19ssl_get_new_sessionEPNS_13SSL_HANDSHAKEE : 1088 -> 1096
~ _srtp_aes_gcm_openssl_alloc : 748 -> 732
~ _srtp_aes_icm_openssl_alloc : 700 -> 684
~ _srtp_crypto_alloc_typed -> _srtp_crypto_alloc : 156 -> 160
~ _srtp_crypto_kernel_init : 1136 -> 1116
~ _srtp_crypto_kernel_load_debug_module : 296 -> 288
~ _srtp_crypto_kernel_load_cipher_type : 352 -> 344
~ _srtp_crypto_kernel_load_auth_type : 352 -> 344
~ _bitvector_alloc : 236 -> 228
~ _srtp_hmac_alloc : 640 -> 624
~ _srtp_null_auth_alloc : 292 -> 284
~ _srtp_null_cipher_alloc : 256 -> 248
~ _srtp_stream_clone : 812 -> 796
~ _srtp_stream_alloc : 1412 -> 1392
~ _srtp_create : 484 -> 468
~ _srtp_update_stream : 924 -> 908
```
