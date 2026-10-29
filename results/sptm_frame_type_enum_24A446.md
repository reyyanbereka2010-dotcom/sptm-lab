# `sptm_frame_type_t` enum — fully recovered (24A446 / 27.0.1, SPTM-820.0.22)

Recovered from `sptm_27.0.1.bin`'s string table (`sptm_new_strings.txt:1276-1317`, the
`frame_type_to_string[]`-style name table preserves declaration order, `SPTM_UNTYPED`=0),
cross-verified against 12 binary sites in the 24A446 kernelcache.

## Values

| Value | Name | Binary evidence |
|---|---|---|
| 0 | SPTM_UNTYPED | (= `PMAP_MAPPING_TYPE_INFER`) |
| 1 | SPTM_UNUSED | |
| 2 | SPTM_DEFAULT | |
| 3 | SPTM_RO | |
| 4 | SPTM_CODE | |
| 5 | SPTM_TXM_CODE | |
| 6 | SPTM_XNU_CODE | |
| 7 | SPTM_XNU_CODE_DBG_RW | |
| 8 | SPTM_KERNEL_ROOT_TABLE | |
| 9 | SPTM_PAGE_TABLE | |
| 10 | SPTM_IOMMU_BOOTSTRAP | |
| **11** | **XNU_DEFAULT** | cmp/mov #0xb at pmap_frame_type_for_pte + pmap.c:4840 path (0xa3963b8, 0xa3b9354…) ✓ |
| 12 | XNU_RO | |
| 13 | XNU_RO_DBG_RW | |
| **14** | **XNU_USER_EXEC** | `sub w,#0xe; cmp #2` range checks (`sptm_type_is_user_executable`), 6+ sites ✓ |
| **15** | **XNU_USER_DEBUG** | id. + pmap.c:5507 (`&& != USER_DEBUG`) ccmp pattern at 0xa39636c-0xa396378 ✓ |
| **16** | **XNU_USER_JIT** | id. + `cmp w8, #0x10` at 0xa39636c ✓ |
| **17** | **XNU_USER_TPRO** (a.k.a. XNU_USER_RW in 24A446) | id. ✓ |
| 18 | XNU_USER_ROOT_TABLE | |
| 19 | XNU_SHARED_ROOT_TABLE | |
| 20 | XNU_PAGE_TABLE | alloc/free retype pairs (11↔0x14) at 0xa394b34/b98 |
| 21 | XNU_PAGE_TABLE_SHARED | |
| 22 | XNU_PAGE_TABLE_ROZONE | alloc/free retype pairs (11↔0x16) at 0xa394b1c/bb0 |
| 23 | XNU_PAGE_TABLE_COMMPAGE | |
| 24 | XNU_IOMMU | |
| **25** | **XNU_ROZONE** | `PMAP_MAPPING_TYPE_ROZONE = XNU_ROZONE` (pmap.h:223); `cmp w2, #0x19` in pmap_frame_type_for_pte @ 0xa3963b0 ✓ |
| 26 | XNU_IO | |
| **27** | **XNU_PROTECTED_IO** | 3 binary sites cmp #0x1b (0xa393e74, 0xa397ec8, 0xa39fdb8, 0xa3a696c) = 3 source sites (pmap.c:1436, 8265, 11863) ✓ |
| 28 | XNU_COPROCESSOR_RO_IO | |
| **29** | **XNU_COMMPAGE_RW** | retype-path immediates 0x1d/0x1e/0x1f ✓ |
| **30** | **XNU_COMMPAGE_RO** | id. ✓ |
| **31** | **XNU_COMMPAGE_RX** | id. ✓ |
| 32 | XNU_TAG_STORAGE | |
| 33 | XNU_STAGE2_ROOT_TABLE | |
| 34 | XNU_STAGE2_PAGE_TABLE | |
| **35** | **XNU_KERNEL_RESTRICTED** | `pmap_is_page_restricted` (pmap.c:2248): `cmp w8, #0x23; cset w0, eq; ret` @ 0xa39a92c; `use_xnu_restricted` branch `mov w2, #0x23` @ 0xa3963ec (pmap_frame_type_for_pte, pmap.c:5460-5464) ✓ |
| 36 | XNU_CPUTRACE_PA_BUFFER | |
| **37** | **XNU_CPUTRACE_VA_BUFFER** | by string order (0x25 never appears as an immediate in any of the 25 sptm_retype call windows — consistent: CPUTRACE VA buffers are never retyped through the XNU GL stub) |
| 38 | XNU_RESTRICTED_IO | |
| 39 | XNU_RESTRICTED_IO_RO | |
| 40 | XNU_RESTRICTED_IO_TELEMETRY | |
| **41** | **XNU_SUBPAGE_USER_ROOT_TABLES** | `mov w2, #0x29` retype site @ 0xa399460 (pmap.c:2911) ✓ |

## Corrections to earlier recovery (supersedes retype_pin_out.txt notes)

- **XNU_ROZONE = 25 (0x19), NOT 35.** **XNU_KERNEL_RESTRICTED = 35 (0x23), NOT 25.**
  Earlier pair had them swapped. Proof: `pmap_frame_type_for_pte` @ 0xa3963a8-bb4 —
  the `cmp w2, #0x23` case takes the `use_xnu_restricted` flag branch
  (`ldrb w8, [0xfffffff007bd0000+0xab4]; tbz w8, #0`) which in source (pmap.c:5460,
  pmap.h:224) is the PMAP_MAPPING_TYPE_RESTRICTED == XNU_KERNEL_RESTRICTED case;
  the `cmp w2, #0x19` case is PMAP_MAPPING_TYPE_ROZONE == XNU_ROZONE (pmap.h:223).
- **XNU_PAGE_TABLE = 20 (0x14), XNU_PAGE_TABLE_ROZONE = 22 (0x16)** — earlier pair also swapped.
- **37 = XNU_CPUTRACE_VA_BUFFER** — resolves §10 step 5's open hunt for 0x25.

## §10 step 5 target values (as correctly identified)

| Target | Name |
|---|---|
| 11 (0xb) | XNU_DEFAULT |
| 17 (0x11) | XNU_USER_TPRO (XNU_USER_RW) |
| 35 (0x23) | XNU_KERNEL_RESTRICTED |
| 37 (0x25) | XNU_CPUTRACE_VA_BUFFER |

These are the four page types whose descriptor (base `0x92200`, stride `0x90`,
dispatch `PTR_FUN_027092270[type*0x12]`) carries a non-null retype-gate method at
slot `+0x70` — i.e. the XNU-side retype callers that gate on
`XNU_DEFAULT` / `XNU_USER_TPRO` / `XNU_KERNEL_RESTRICTED` / `XNU_CPUTRACE_VA_BUFFER`.
