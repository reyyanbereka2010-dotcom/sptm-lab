## syslogd

> `/usr/sbin/syslogd`

### Sections with Same Size but Changed Content

- `__TEXT.__const`
- `__TEXT.__unwind_info`
- `__DATA_CONST.__const`

```diff

-409.60.2.0.0
-  __TEXT.__text: 0x13670
+409.40.3.0.0
+  __TEXT.__text: 0x1352c
   __TEXT.__auth_stubs: 0xe00
   __TEXT.__const: 0xc8
-  __TEXT.__cstring: 0x3606
+  __TEXT.__cstring: 0x352c
   __TEXT.__unwind_info: 0x338
   __DATA_CONST.__const: 0xf18
   __DATA_CONST.__auth_got: 0x700

   - /usr/lib/libbsm.0.dylib
   Functions: 222
   Symbols:   251
-  CStrings:  572
+  CStrings:  570
 
Functions:
~ sub_10000961c : 672 -> 348
CStrings:
- "[Sender syslogd] [Level 3] [PID %u] [Facility syslog] [Message prepending uid %lu request for uid %lu]"
- "[Sender syslogd] [Level 3] [PID %u] [Facility syslog] [Message prepending uid %lu's (gid %lu) request for gid %lu]"
```
