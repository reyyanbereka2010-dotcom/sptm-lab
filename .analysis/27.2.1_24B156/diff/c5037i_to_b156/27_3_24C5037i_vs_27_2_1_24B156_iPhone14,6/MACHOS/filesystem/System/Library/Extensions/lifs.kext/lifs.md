## lifs

> `/System/Library/Extensions/lifs.kext/lifs`

### Sections with Same Size but Changed Content

- `__DATA.__data`
- `__DATA_CONST.__mod_init_func`
- `__DATA_CONST.__mod_term_func`
- `__DATA_CONST.__const`

```diff

-974.60.5.0.0
+974.40.12.0.0
   __TEXT.__os_log: 0x1ffc
   __TEXT.__cstring: 0x2a13
   __TEXT.__const: 0x348
-  __TEXT_EXEC.__text: 0x20ee4
+  __TEXT_EXEC.__text: 0x20e08
   __TEXT_EXEC.__auth_stubs: 0xfb0
   __DATA.__data: 0x578
   __DATA.__common: 0x138

   __DATA_CONST.__auth_got: 0x7d8
   __DATA_CONST.__got: 0x88
   __DATA_CONST.__auth_ptr: 0x8
-  Functions: 464
-  Symbols:   1250
+  Functions: 463
+  Symbols:   1249
   CStrings:  524
 
Symbols:
+ add_sillyrename_entry.kalloc_type_view_2093
+ add_sillyrename_entry.kalloc_type_view_2116
+ cleanup_sillyrename_entries.kalloc_type_view_2214
+ lifs_mirror_mount_domount.kalloc_type_view_1229
+ move_sillyrename_entries.kalloc_type_view_2188
- _lifs_mark_setattr_supported
- add_sillyrename_entry.kalloc_type_view_2144
- add_sillyrename_entry.kalloc_type_view_2167
- cleanup_sillyrename_entries.kalloc_type_view_2265
- lifs_mirror_mount_domount.kalloc_type_view_1331
- move_sillyrename_entries.kalloc_type_view_2239
Functions:
~ _lifs_vnop_setattr : 1384 -> 1388
- _lifs_mark_setattr_supported
```
