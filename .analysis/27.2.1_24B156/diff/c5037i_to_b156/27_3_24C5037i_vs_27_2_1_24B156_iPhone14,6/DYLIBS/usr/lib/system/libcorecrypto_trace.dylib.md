## libcorecrypto_trace.dylib

> `/usr/lib/system/libcorecrypto_trace.dylib`

```diff

-2109.60.2.0.0
-  __TEXT.__text: 0x8cc4c
+2109.40.22.0.0
+  __TEXT.__text: 0x8cc34
   __TEXT.__cstring: 0x5c76
   __TEXT.__const: 0x204f8
   __TEXT.__fips_hmacs: 0x20

   - /usr/lib/system/libsystem_platform.dylib
   - /usr/lib/system/libsystem_pthread.dylib
   - /usr/lib/system/libsystem_trace.dylib
-  Functions: 2660
+  Functions: 2661
   Symbols:   2982
   CStrings:  561
 
Functions:
~ _ccn_divides1 : 152 -> 112
+ _ccpad_pkcs7_ecb_decrypt
+ _ccpad_pkcs7_decrypt
~ _ccz_set_bit : 196 -> 224
~ _ccder_decode_rsa_pub : 292 -> 264
+ sub_2ca2b8f74
~ _OUTLINED_FUNCTION_4 : 28 -> 44
- _ccpad_pkcs7_ecb_decrypt
- _ccpad_pkcs7_decrypt
```
