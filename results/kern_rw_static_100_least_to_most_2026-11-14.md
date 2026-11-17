# 100 static kern-rw shapes — least → most promising

**Look-only inventory.** Mix of curated pins (this lab’s [O] write/read shapes)
and A446→B119 `candidate_triage.csv` rows scored for write-relevance.
**None of these is a demonstrated `kread`/`kwrite` backend.**

```
target proof: CLOSED
kread backend: NONE
kwrite backend: NONE
```

| # | score | id / VA | label | class | note |
|--:|------:|---|---|---|---|
| 1 | 5 | `0xa79db24` | WS-A ldrsw depth-1 (bounded enum) | false-pos | CLOSED identical in 27.2 |
| 2 | 8 | `sel6-out` | IOSurface sel6 outbuf KASLR | leak-dead | 0 kernel ptrs [O] |
| 3 | 10 | `copyin×420` | copyin census | copy | all capped [O] |
| 4 | 11 | `copyinstr×44` | copyinstr census | copy | maxlen capped [O] |
| 5 | 14 | `JPEG-table` | AppleJPEGDriver 2022 table | iokit | 0 OOB candidates; 0 semantic 27.2 delta |
| 6 | 16 | `IOS-tableA` | IOSurfaceRoot table-A ×60 | iokit | uc_size 0 OOB; var-size CLOSED |
| 7 | 18 | `0x9c5f59c` | IOSurface sel58 user-out store | copyout | userspace dest helper, not kwrite |
| 8 | 22 | `openable-UC` | 21 openable IOKit classes census | iokit | 0 non-ANE OOB stores on openable surface |
| 9 | 24 | `IMF-sel15` | IMF/CLCD sel15 | iokit | debug-enabled gated permanent fail |
| 10 | 26 | `IOS-sel34` | IOSurface sel34 | iokit | entitlement-walled |
| 11 | 28 | `0xa507dec` | NECP TLV walker | net | cmp/b.lo present [O] |
| 12 | 30 | `0xa51f4f4` | NECP resolver TLV (legacy pin) | net | 27.2 rewrite; no device fire |
| 13 | 32 | `ANE-idx` | ANE openable idxstore only | iokit | only idx stores; program unreachable |
| 14 | 34 | `USB-ncm` | usb.networking tiny-UB pair | usb | gadget path; not sandbox UC |
| 15 | 36 | `IOUSBHost` | IOUSBHostFamily descriptor byte | usb | no store; B119 null/type checks |
| 16 | 38 | `0x9a0cc28` | IOHID caps sibling #4 | oob-read | patched B119 |
| 17 | 39 | `0x9a07b50` | IOHID caps sibling #3 | oob-read | patched B119 |
| 18 | 40 | `0x9a078ec` | IOHID caps sibling #2 | oob-read | patched B119 |
| 19 | 41 | `0xfffffff00a45f100` | (stripped) | behavioral/unresolved | call-graph change (+- / -mov,strh) with no lifetime callee; semantic delta, no 84495 link |
| 20 | 41 | `0xfffffff00a4a09fc` | (stripped) | behavioral/unresolved | mnemonic sequence similarity 0.20 with size 90→238; the replace block did not pair these two functio |
| 21 | 41 | `0xfffffff00a4bf3f0` | (stripped) | behavioral/unresolved | call-graph change (+cmp+17,add+14,mov+11,ldrb+7 / -cbnz) with no lifetime callee; semantic delta, no |
| 22 | 41 | `0xfffffff00a5b2d28` | (stripped) | behavioral/unresolved | call-graph change (+mov+2,ldr+2,cbz,bl / -add+4,adrp+4,ldadd+4,tbnz+2) with no lifetime callee; sema |
| 23 | 41 | `0xfffffff00a5be4a8` | (stripped) | behavioral/unresolved | call-graph change (+ldr+5,mov+3,adrp,str / -cmp+3,add+2,b.hi+2,ldrb) with no lifetime callee; semant |
| 24 | 41 | `0xfffffff00a63df8c` | (stripped) | behavioral/unresolved | call-graph change (+add+3,mov+3,adrp+2,ldr+2 / --) with no lifetime callee; semantic delta, no 84495 |
| 25 | 41 | `0xfffffff00a65c7ac` | (stripped) | behavioral/unresolved | call-graph change (+mov+8,movk+3,ldp / -ldr+29,cbnz+6,str+5,bl+3) with no lifetime callee; semantic  |
| 26 | 41 | `0xfffffff00a678a9c` | (stripped) | behavioral/unresolved | call-graph change (+mov+12,add+2,movk+2,ldp / -ldr+24,bl+3,cbnz+3,str) with no lifetime callee; sema |
| 27 | 41 | `0xfffffff00a6848c8` | (stripped) | behavioral/unresolved | call-graph change (+mov+3,bl / --) with no lifetime callee; semantic delta, no 84495 link |
| 28 | 41 | `0xfffffff00a6cb240` | (stripped) | behavioral/unresolved | call-graph change (+stp+2,str+2,ldrh+2,bl+2 / -ldp+6,mov+4,add+2,adrp+2) with no lifetime callee; se |
| 29 | 41 | `0xfffffff00a890fb4` | (stripped) | behavioral/unresolved | call-graph change (+str+5,b.ne+2,mov,ldr / -add+4,b.hs+3,ldrh+2,stp) with no lifetime callee; semant |
| 30 | 41 | `0xfffffff00a89640c` | (stripped) | behavioral/unresolved | call-graph change (+ldr+10,mov+8,adrp+8,str+7 / --) with no lifetime callee; semantic delta, no 8449 |
| 31 | 41 | `0xfffffff00a896910` | (stripped) | behavioral/unresolved | call-graph change (+ldr+11,mov+8,adrp+8,str+7 / --) with no lifetime callee; semantic delta, no 8449 |
| 32 | 41 | `0xfffffff00a21b360` | (stripped) | unknown/unresolved | delta (+mov,cbz,cbnz / --) has insufficient identity: no symbol, no source literal, no call/atomic s |
| 33 | 41 | `0xfffffff00a236f14` | (stripped) | unknown/unresolved | delta (+mov+2,add,adrp,bl / --) has insufficient identity: no symbol, no source literal, no call/ato |
| 34 | 41 | `0xfffffff00a3010f8` | (stripped) | unknown/unresolved | delta (+add+2,mov,ldr,cmp / --) has insufficient identity: no symbol, no source literal, no call/ato |
| 35 | 41 | `0xfffffff00a32ca84` | (stripped) | unknown/unresolved | delta (+b,b.ne / -mov+3,cbz,b.eq) has insufficient identity: no symbol, no source literal, no call/a |
| 36 | 42 | `0xfffffff00a2358d8` | (stripped) | behavioral/unresolved | call-graph change (+ldr+40,str+7,stp+6,add+5 / -mov+16,stur+2,sxtw) with no lifetime callee; semanti |
| 37 | 42 | `0x9a0cd14` | IOHID caps secondary-table OOB read | oob-read | read→HID record; patched B119 |
| 38 | 43 | `0xfffffff00a2ff1dc` | (stripped) | bounds/unresolved | source file vm_fault.c; overlaps CVE-2026-112576 COW cluster (named on macOS control) and other VM C |
| 39 | 43 | `0xfffffff00a365794` | (stripped) | bounds/unresolved | source file vm_object_internal.h; overlaps CVE-2026-112576 COW cluster (named on macOS control) and  |
| 40 | 43 | `0xfffffff00a2f72b8` | (stripped) | unknown/unresolved | source file vm_object_internal.h; overlaps CVE-2026-112576 COW cluster (named on macOS control) and  |
| 41 | 43 | `0xfffffff00a2fe098` | (stripped) | unknown/unresolved | source file vm_object_internal.h; overlaps CVE-2026-112576 COW cluster (named on macOS control) and  |
| 42 | 43 | `0xfffffff00a33ca04` | (stripped) | unknown/unresolved | source file vm_object_internal.h; overlaps CVE-2026-112576 COW cluster (named on macOS control) and  |
| 43 | 43 | `0xfffffff00a33f0c8` | (stripped) | unknown/unresolved | source file vm_object_internal.h; overlaps CVE-2026-112576 COW cluster (named on macOS control) and  |
| 44 | 43 | `0xfffffff00a3660c0` | (stripped) | unknown/unresolved | source file vm_object_internal.h; overlaps CVE-2026-112576 COW cluster (named on macOS control) and  |
| 45 | 43 | `0xfffffff00a4b3fbc` | (stripped) | unknown/unresolved | delta (+- / -add+3,cmp+2,b.hs,b.lo) has insufficient identity: no symbol, no source literal, no call |
| 46 | 43 | `0xfffffff00a4c7cb8` | (stripped) | unknown/unresolved | delta (+b.ls / -cbz,cmp,b.hi,b.hs) has insufficient identity: no symbol, no source literal, no call/ |
| 47 | 43 | `0xfffffff00a4e9c44` | (stripped) | unknown/unresolved | delta (+bl+2,mov,ldr,str / --) has insufficient identity: no symbol, no source literal, no call/atom |
| 48 | 43 | `0xfffffff00a554548` | (stripped) | unknown/unresolved | delta (+ldr+14,strh+11,mov+8,ldrb / -sturh+3,sub) has insufficient identity: no symbol, no source li |
| 49 | 43 | `0xfffffff00a5ffc6c` | (stripped) | unknown/unresolved | delta (+b.lt,cbz,ubfx / -cmp+2,adrp,ldr,tbnz) has insufficient identity: no symbol, no source litera |
| 50 | 43 | `0xfffffff00a68ded0` | (stripped) | unknown/unresolved | delta (+mov+8,movk+4,b.hi / -cbnz+8,ldr+7,bl+7,str+5) has insufficient identity: no symbol, no sourc |
| 51 | 43 | `0xfffffff00a6945f4` | (stripped) | unknown/unresolved | delta (+subs,ccmp / -cmp+2,sub,mov,and) has insufficient identity: no symbol, no source literal, no  |
| 52 | 43 | `0xfffffff00a698a6c` | (stripped) | unknown/unresolved | delta (+cbz+3,ldp+3,cbnz+2,b.eq+2 / -b.ne+4,tbnz+2,mov,str) has insufficient identity: no symbol, no |
| 53 | 43 | `0xfffffff00a85a924` | (stripped) | unknown/unresolved | delta (+ldur+3,sub+2,ldr+2,bl+2 / -add+6,mov+2,adrp+2,movk+2) has insufficient identity: no symbol,  |
| 54 | 43 | `0xfffffff00a877348` | (stripped) | unknown/unresolved | delta (+str+8,ldr+6,csel / -mov+10,add+6,ldp+6,cmp+5) has insufficient identity: no symbol, no sourc |
| 55 | 43 | `0xfffffff00a878c34` | (stripped) | unknown/unresolved | delta (+mov+3,stp,csel,cbnz / -ldr+10,str+3,cmp+3,b.hs+2) has insufficient identity: no symbol, no s |
| 56 | 43 | `0xfffffff00a8835ec` | (stripped) | unknown/unresolved | delta (+- / -add+4,cmp+4,b.hs+2,b.lo+2) has insufficient identity: no symbol, no source literal, no  |
| 57 | 43 | `0xfffffff00a8856b0` | (stripped) | unknown/unresolved | delta (+str+12,ldr+7,add+3 / -stur+10,ldur+6,sub+5,stp+2) has insufficient identity: no symbol, no s |
| 58 | 43 | `0xfffffff00a88ea48` | (stripped) | unknown/unresolved | delta (+- / -add+4,cmp+4,b.hs+2,b.lo+2) has insufficient identity: no symbol, no source literal, no  |
| 59 | 43 | `0xfffffff00a88f8a0` | (stripped) | unknown/unresolved | delta (+- / -cmp+6,add+5,b.hs+3,b.lo+3) has insufficient identity: no symbol, no source literal, no  |
| 60 | 43 | `0xfffffff00a89b0e4` | (stripped) | unknown/unresolved | delta (+mov+3 / -add+6,cmp+4,ccmp+4,b.lo+4) has insufficient identity: no symbol, no source literal, |
| 61 | 44 | `0xfffffff00a2f1118` | (stripped) | behavioral/unresolved | source file vm_object_internal.h; overlaps CVE-2026-112576 COW cluster (named on macOS control) and  |
| 62 | 44 | `0xfffffff00a2f2c2c` | (stripped) | behavioral/unresolved | source file vm_fault.c; overlaps CVE-2026-112576 COW cluster (named on macOS control) and other VM C |
| 63 | 44 | `0xfffffff00a2f8c00` | (stripped) | behavioral/unresolved | source file vm_object_internal.h; overlaps CVE-2026-112576 COW cluster (named on macOS control) and  |
| 64 | 44 | `0xfffffff00a3aa454` | (stripped) | behavioral/unresolved | call-graph change (+adrp+6,cbnz+6,add+4,ldr+4 / -b+8,cbz+7,mov+3,cmp+3) with no lifetime callee; sem |
| 65 | 44 | `0xfffffff00a996a50` | (stripped) | behavioral/unresolved | call-graph change (+mov+3,stp,bl,ldp / -ubfiz) with no lifetime callee; semantic delta, no 84495 lin |
| 66 | 44 | `0xfffffff00a284098` | (stripped) | unknown/unresolved | delta (+ldr+3,and+3,mov+2,strb / --) has insufficient identity: no symbol, no source literal, no cal |
| 67 | 44 | `0xfffffff00a2dbbd8` | (stripped) | unknown/unresolved | delta (+- / -add,ldr,adrp) has insufficient identity: no symbol, no source literal, no call/atomic s |
| 68 | 44 | `0xfffffff00a2dbf9c` | (stripped) | unknown/unresolved | delta (+mov+2,ldr+2,xtn+2,add / -strb+4,cmp+3,cset+3,ldp) has insufficient identity: no symbol, no s |
| 69 | 44 | `0xfffffff00a7afbc0` | (stripped) | unknown/unresolved | delta (+b.ne+2,ldr,str / -mov+4,and+2,cbnz+2,b.eq+2) has insufficient identity: no symbol, no source |
| 70 | 44 | `decmpfs` | decmpfs 113910 under-produce | kread | confirmed disclosure; NOT write |
| 71 | 45 | `0xfffffff00a29b430` | (stripped) | behavioral/unresolved | call-graph change (+mov+13,bl+4,cbnz+3,ret+2 / -stp+2,retab) with no lifetime callee; semantic delta |
| 72 | 46 | `0xfffffff00a318cec` | (stripped) | unknown/unresolved | delta (+add+2,sub,stur,b / --) has insufficient identity: no symbol, no source literal, no call/atom |
| 73 | 46 | `0xfffffff00a35163c` | (stripped) | unknown/unresolved | delta (+add+2,adrp,b,mrs / --) has insufficient identity: no symbol, no source literal, no call/atom |
| 74 | 46 | `0xfffffff00a352798` | (stripped) | unknown/unresolved | delta (+- / -mov,cmp,ldrb,and) has insufficient identity: no symbol, no source literal, no call/atom |
| 75 | 46 | `AppleAVD` | AppleAVD processFrameDone ring | media | B119 guard; NotPrivileged |
| 76 | 46 | `0xfffffff00a898704` | _netif_gso_tcp_segment_mbuf | unknown/unresolved | delta (+str+2,csel / -add+7,cmp+6,b.hs+3,b.lo+3) has insufficient identity: no symbol, no source lit |
| 77 | 47 | `0xfffffff00aa79a90` | ___vm_entry_lock_valid_panic | behavioral/unresolved | mnemonic sequence similarity 0.10 with size 141→35; the replace block did not pair these two functio |
| 78 | 48 | `ANE-84494` | ANE 112696/84494 program path | oob-write-adv | advisory; map unreachable |
| 79 | 49 | `0xfffffff00aa761ec` | _vm_fault_init | unknown/unresolved | delta (+ret / -adrp+3,add+3,mov+2,ldr) has insufficient identity: no symbol, no source literal, no c |
| 80 | 50 | `0xfffffff00a4df120` | (stripped) | lifetime/unresolved | mnemonic sequence similarity 0.25 with size 423→252; the replace block did not pair these two functi |
| 81 | 50 | `AVE-PSInfo` | AppleAVE2 AVE_PSInfo_Make | intra-obj | intra-object; VT fields unstuck |
| 82 | 52 | `0xa214fe4` | ipc_port_request type OOB READ | oob-read | read side of request-table family |
| 83 | 54 | `mbuf-sum` | m_sum16 / m_adj_sum16 | oob-read | 112476 read-bounds; patched |
| 84 | 55 | `0xfffffff00a582484` | (stripped) | lifetime/unresolved | refcount-shaped (+add+5,mov+5,adrp+4,ldadd+3 / --; atomics: bitflag/ambiguous,refcount-dec,refcount- |
| 85 | 55 | `0xfffffff00a5836a4` | (stripped) | lifetime/unresolved | refcount-shaped (+add+4,adrp+4,ldadd+3,mov+2 / --; atomics: bitflag/ambiguous,refcount-dec) but no s |
| 86 | 56 | `0xaa064c4` | IOSKMapper::free | lifetime | was plausible 84495; SOURCE-EXCLUDED |
| 87 | 57 | `0xfffffff00a4617c8` | (stripped) | lifetime/unresolved | refcount-shaped (+add+10,mov+8,adrp+6,bl+5 / -eor+8,movk+8,mul+4,ldr+3; atomics: refcount-dec,ticket |
| 88 | 57 | `0xfffffff00a4f5650` | (stripped) | lifetime/unresolved | refcount-shaped (+mov+5,add+4,adrp+4,ldadd+3 / --; atomics: bitflag/ambiguous,counter-add,refcount-d |
| 89 | 57 | `0xfffffff00a6912dc` | (stripped) | lifetime/unresolved | refcount-shaped (+ldr+22,mov+9,str+9,cbnz+2 / -b+3,b.eq+2,stp,add; atomics: bitflag/ambiguous,counte |
| 90 | 57 | `0xfffffff00a6b9ec8` | (stripped) | lifetime/unresolved | refcount-shaped (+sub+8,ldp+6,movk+4,adrp+2 / -mov+6,bl+3,b+2,cbnz+2; atomics: bitflag/ambiguous,ref |
| 91 | 57 | `0xfffffff00a6c43e8` | (stripped) | lifetime/unresolved | refcount-shaped (+mov+6,movk+2,add,ldadd / -cbnz+3,bl+2,tbnz,b; atomics: bitflag/ambiguous,refcount- |
| 92 | 57 | `0xfffffff00a6ca574` | (stripped) | lifetime/unresolved | refcount-shaped (+mov+22,ldr+20,add+15,bl+11 / --; atomics: refcount-dec,ticket-lock) but no symbol  |
| 93 | 58 | `0xa215e24` | _ipc_port_dnnotify | lifetime | was plausible 84495; SOURCE-EXCLUDED |
| 94 | 60 | `84495-unres` | CVE-2026-84495 exact site (unnamed) | uaf-adv | class fixed; function unknown |
| 95 | 62 | `AFK-absent` | AFK shared-memory UC presence | reach | registry: service ABSENT on SE3 |
| 96 | 70 | `0x88db490` | AppleFirmwareKit sel1 counted overwrite | counted-ow | client+0x108+i*8 shape; UC absent |
| 97 | 76 | `0x9c5c1c0` | IOSurface sel17 UAF write-shaped | uaf-write | reachable; typed-zone; 27.2 NotReady |
| 98 | 80 | `0xa214eac` | ipc_port_request sparm RMW | oob-rmw | family; 27.2 bounds |
| 99 | 84 | `0xa21475c` | ipc_port_request alloc OOB store | oob-write | sibling store; producer unfired |
| 100 | 90 | `0xa215050` | ipc_port_request cancel Site2 OOB str | oob-write | BEST static kwrite SHAPE; unfired; 27.2 brk |

## Most promising end (read upward from #100)

| Rank | Why it sits high | Why it still is NOT kern rw |
|---|---|---|
| ipc Site2 `…a215050` | Real `str` past a computed bound on 24A446 | Producer never supplies OOB index; fixed in 27.2 |
| ipc alloc/sparm siblings | Same request-table family | Same producer / 27.2 bounds |
| IOSurface sel17 UAF | Reachable write-shaped teardown | Typed `kalloc_type` reclaim; 27.2 NotReady |
| AFK sel1 counted OW | Classic counted heap overwrite shape | AFK shared-memory UC **absent** on SE3 |

## Sources
- Curated: `results/kern_rw_hunt_no_sptm_2026-11-14.md`, `kwrite_search_24A446.md`, `iohid_caps_oob_exact_pair`, `ghidra_delta_write_recheck`
- Bulk fill: `results/scanner_eval_2026-11-10/candidate_triage.csv` (auto score capped ≤68 so it cannot outrank curated write shapes)
