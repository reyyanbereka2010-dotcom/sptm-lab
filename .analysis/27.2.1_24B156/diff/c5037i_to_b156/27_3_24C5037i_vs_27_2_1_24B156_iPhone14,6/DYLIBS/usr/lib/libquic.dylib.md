## libquic.dylib

> `/usr/lib/libquic.dylib`

```diff

-6681.60.32.0.0
-  __TEXT.__text: 0xd159c
+6681.42.3.0.0
+  __TEXT.__text: 0xd116c
   __TEXT.__objc_methlist: 0x244
   __TEXT.__const: 0x3b5
   __TEXT.__cstring: 0x8907
-  __TEXT.__oslogstring: 0x1271c
-  __TEXT.__unwind_info: 0xd20
+  __TEXT.__oslogstring: 0x12684
+  __TEXT.__unwind_info: 0xd18
   __TEXT.__objc_stubs: 0x0
   __TEXT.__auth_stubs: 0x0
   __TEXT.__objc_classname: 0x0

   __AUTH_CONST.__const: 0xcd0
   __AUTH_CONST.__cfstring: 0x1320
   __AUTH_CONST.__objc_const: 0xf8
-  __AUTH_CONST.__auth_got: 0xdd8
+  __AUTH_CONST.__auth_got: 0xdd0
   __AUTH_CONST.__auth_ptr: 0x0
   __AUTH.__objc_data: 0x28
   __AUTH.__data: 0x118

   - /System/Library/Frameworks/Security.framework/Security
   - /usr/lib/libSystem.B.dylib
   - /usr/lib/libobjc.A.dylib
-  Functions: 1161
-  Symbols:   1665
-  CStrings:  2625
+  Functions: 1160
+  Symbols:   1663
+  CStrings:  2623
 
Symbols:
- _nw_quic_connection_add_derived_tls_epsk
- _quic_packet_insert_frame
Functions:
~ _quic_stream_send_create : 3324 -> 3136
~ _quic_crypto_setup_flow_control : 1624 -> 1596
~ _quic_conn_send_internal : 936 -> 908
~ _quic_conn_can_send_frames : 1548 -> 1332
~ __quic_packet_builder_assemble : 7016 -> 6828
~ __quic_packet_builder_calculate_size : 2204 -> 2052
~ _quic_fc_setup_stream : 1992 -> 1964
~ ___quic_crypto_tls_start_block_invoke : 1212 -> 1196
- _quic_packet_insert_frame
CStrings:
- "%{public}s deferring DATAGRAM flow: real transport parameters not yet available"
- "%{public}s outbound data is pending, but in 0-RTT phase, sending anyway"
```
