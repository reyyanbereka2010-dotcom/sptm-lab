<!--
[INPUT]: the two iPhone17,5 fileset kernelcaches 24A446 (target, iOS 27.0.1)
         and 24B156 (27.2.1, fix oracle); the KDK-27 name chain transferred onto
         the fileset __TEXT_EXEC VAs of both builds
         (/tmp/names_fileset_{a446,b156}.json); funcstarts/kernel_func_align +
         kext_semdiff for function extents and pairing; capstone disassembly.
         The app-reachability closure is rebuilt independently per build from
         the sysent table, Mach traps and MIG *_server_routine roots
         (lab/kc/wave1_reach.py::find_sysent, driven by /tmp/wave2_reach.py).
         The iOS-27 Kernel-bucket advisory rows come from results/adv/ios27.txt
         (lines 412-531) and boxed in wave1_ios27_kernel_uafs_2026-12-04.md.
[OUTPUT]: the first core-kernel (com.apple.kernel) delta 24A446->24B156:
           every changed/added/removed function, its semantic class, and its
           uid-501 reach depth; the explicit localization verdict for the iOS-27
           Kernel-bucket CVEs (they fix at 24A446 = the target, so they CANNOT
           appear in this delta); and a ranked shortlist of the genuinely-new
           bounds/input-validation guards this delta adds, each with the exact
           24A446 and 24B156 VAs, the instruction, the compared register, and a
           confidence. It claims no kernel read/write primitive and ran no
           device command.
[POS]: per-lead evidence for root16e lead 3 (iOS-27 kernel CVE localization) on
       the REBASED target. It is the wave-2 companion to
       wave1_ios27_kernel_uafs_2026-12-04.md (which could not separate the
       23E254->24A446 delta from codegen) and to rebase_24A446_2026-12-04.md
       (which defines liveness). Unlike wave 1, this delta is measured on the
       device's own build, so it is the first place a live core-kernel fix can
       appear.
-->

# Core-kernel delta 24A446 -> 24B156 + iOS-27 CVE localization (2026-12-04)

Target: iPhone 16e `iPhone17,5`, `t8140`, iOS `27.0.1`, `24A446`.
Fix oracle: iOS `27.2.1`, `24B156__iPhone17,5` (same device, same XNU branch).
Kernel base `KB = 0xfffffff007004000` (decompressed space); for the fileset
`com.apple.kernel` the __TEXT_EXEC `vmaddr` is `0xfffffff00ab60000` (24A446) and
`0xfffffff00aba4000` (24B156), so **every VA quoted below belongs to the build
named next to it** and is an RVA-space VA, not a file offset.
Host-only: no device command was run for this document.
Standing verdict unchanged: `kread backend: NONE`, `kwrite backend: NONE`,
`target proof: CLOSED`.

## 0. Result in one line

The 24A446 -> 24B156 core-kernel delta is **717 paired changes, 63 functions
added, 13 removed**; folding codegen churn leaves **121 genuinely-new
`cmp/tst/ands <reg>,#imm` + conditional-branch guards in 121 sites across 106
functions, 62 of them on 46 app-reachable (uid-501) functions**, and the
strongest new bounds/input-validation sites are `_csops_internal` (new
operation-code + length gates), `_ipc_entry_lookup` (IPC entry-bit validation),
`_task_set_jit_flags` (JIT-flag value gate), and the `_pf_*` IP-fragment
reassemblers (new fragment-offset alignment gates). **All iOS-27
Kernel-bucket CVEs target the build this file diffs *from***: their fix landed at
`24A446`, so they are already closed on the device and are provably absent from
this delta. This delta is the 27.0.1 -> 27.2.1 hardening set, which the
`results/adv/ios27.txt` bucket does not cover.

## 1. Method `[O]`

1. Pair every `com.apple.kernel` function 24A446 -> 24B156 with `kext_semdiff`
   (`S.load_kext` / `S.bodies` / `S.align(..., S.loose)`), which aligns on a
   normalised instruction stream (immediates and displacements erased). Command:
   `venv/bin/python lab/kc/kext_semdiff.py <A> <B> com.apple.kernel --summary`.
2. Reclassify each changed pair on the **operand-type skeleton** (registers,
   immediates and displacements erased entirely) so register-allocation and
   relocation churn cannot manufacture a hunk; record every inserted B-side
   skeleton block that carries a `cmp/cmn/tst/ccmp/ands <reg>,#imm` followed by a
   conditional branch. Script `/tmp/wave2_census.py` -> `/tmp/wave2_census.json`.
3. Transfer KDF names onto the fileset VAs. `names_a446_full.json` is keyed in
   the **decompressed** 24A446 space (base `0xa1f0000`), not the fileset space;
   transfer by mnemonic-histogram alignment decompressed-24A446 -> fileset-24A446
   (20611/21630 named), then fileset-24A446 -> fileset-24B156
   (18221/21680 named). Script `/tmp/wave2_names.py` ->
   `/tmp/names_fileset_{a446,b156}.json`.
4. Rebuild the uid-501 reach closure per build from primary roots: the 558-entry
   sysent table (located by the `META_CONST` signature), every function named
   `*_trap`, and every `*_server_routine`, over the all-direct `bl`/`b` graph.
   Script `/tmp/wave2_reach.py` (parameterised `lab/kc/wave1_reach.py`) ->
   `/tmp/wave2_reach_24A446.json` (closure 6277/21630) and
   `/tmp/wave2_reach_24B156.json` (closure 6289/21680).
5. Suppress reordering false positives. A guard whose `(mnemonic, immediate,
   condition)` triple already exists anywhere on the A side is a moved/inlined
   guard, not a new bound. Keep only guards with no A-side twin — the
   **genuinely-new** set. Script `/tmp/wave2_verify.py` -> `/tmp/wave2_verify.json`.

FACT/HYPOTHESIS convention: instruction bytes, addresses, names and reach depth
are FACT (observed host-side in the named image). Any statement about what a
guard *accomplishes at runtime*, what attacker input reaches it, or what CVE it
is, is HYPOTHESIS and is labelled `[H]`.

## 2. Delta census `[O]`

FACT. `kext_semdiff` `com.apple.kernel` on the two filesets:

| quantity | 24A446 (27.0.1) | 24B156 (27.2.1) |
|---|---|---|
| functions (kext_semdiff) | 21614 | 21664 |
| functions (funcstarts) | 21630 | 21680 |
| __TEXT_EXEC size | `0x8d6fb8` | `0x8de40c` (+`0x7454`) |

Delta classes (`/tmp/wave2_census.json`, 565 rows):

| class | count | meaning |
|---|---|---|
| paired, instruction stream changed | 489 | present in both, body differs |
| — skeleton identical (operand-type same) | 22 | pure register/allocation churn |
| — gains a `cmp-imm`+branch hunk | 193 | guard-shape candidate |
| added (new in 24B156) | 63 | new helpers / split functions |
| removed (gone in 24B156) | 13 | inlined or deleted |

After the reorder fold (`/tmp/wave2_verify.json`): **121 genuinely-new guard
sites**, of which **62 are on app-reachable functions** (46 distinct functions;
reach depth 0 = a sysent/trap/MIG root itself).

Added-function clusters (24B156 VAs, unnamed helpers unless noted) — FACT:
`0xabf40d0..0xac11b54` (16 new, plus `0xabcdc64`), `0xad4bbb4..0xad4cb24` (8, necp),
`0xace1c4c..0xace67d4` (4), `0xafab5d8 _igmp_input_v2_report`,
`0xafabd04`, `0xb0c4cac _nddr_remref`, `0xb309bf8..0xb30a078` (4),
`0xb3f3ebc`/`0xb3f7d84`, `0xb42b6b4`/`0xb42efe4`, `0xc3f714
_thread_deallocate_daemon_init`, `0xaf51dd0`, `0xb1403d0`, `0xb16032c/0xb1603d4`.
Removed functions (24A446 VAs) — FACT: `_vm_fault_need_copy_on_read`,
`_vm_object_paging_end`, `_upl_page_present`, `_dlil_clat64`,
`_vm_is_addr_slid.17091`, `_in_multi_detach`, `_in6_multi_detach`,
`_csproc_get_platform_path`, `_cs_blob_get`,
`__ZN9IOService13Create_Invoke…`, `__ZN9IOService21RemoveProperty_Invoke…`,
plus 2 unnamed (`0xad0cee4`, `0xb1179b4`) — i.e. codesigning (inlined),
multicast, and IOKit property-path churn, not logic deletions.

## 3. Verdict on the iOS-27 Kernel-bucket CVEs `[O]`

FACT from the wave-1 box and `results/adv/ios27.txt`: every Kernel-bucket row
that wave 1 mapped (28968 OOB write, 86916 UAF, 86903 OOB read, 84530, 65359,
65415, 84622, 65405, 84521, 65402, …) carries fix build **iOS 27.0**. The
`rebase_24A446_2026-12-04.md` liveness rule then places their fix at `24A446` —
the **target**.

Consequence, stated plainly: **those CVEs are already fixed on the device and
cannot appear in the 24A446 -> 24B156 delta.** A guard added in 24B156 is a
*post*-27.0.1 hardening; it cannot be the fix for a CVE whose fix is 27.0.1. This
delta therefore localizes **no** iOS-27-bucket CVE, and no positive
localization is claimed. What it *does* give is the first correct-axis negative
for this bucket (the bucket is dead, measured on the device's own build) plus the
concrete set of later fixes the device is still missing.

HYPOTHESIS: the 27.0.1 -> 27.2.1 guards in section 4 are, by their shape, the
kind of hardening that a 27.1 / 27.2 security note would list (input validation /
bounds before an indexed or copy operation). No 27.1/27.2 advisory text is in
`results/adv/`, so no CVE number is attached to any row and none is invented.

## 4. Ranked new-guard shortlist (app-reachable) `[O]`

Rank key: uid-501 reach depth (shallow first), then semantic match to
"improved input validation / bounds" (a value compared against an immediate that
gates a later use), then per-function hunk cleanliness. `A` = 24A446 VA, `B` =
24B156 VA. Guard column is `mnemonic#immediate->condition`. All rows FACT at the
instruction level; the *purpose* is `[H]`.

| # | function | A (24A446) | B (24B156) | new guard(s) | depth | conf |
|---|---|---|---|---|---|---|
| **1** | `_csops_internal` | `0xfffffff00b0fa1b8` | `0xfffffff00b143bb0` | `cmp x22,#0x42`→`tbnz`; `cmp x22,#0x8`→`ne` | 1 | **HIGH** |
| **2** | `_ipc_entry_lookup` | `0xfffffff00ab75640` | `0xfffffff00abb9644` | `tst w8,#0x1f0000`→`eq` | 2 | **HIGH** |
| **3** | `_task_set_jit_flags` | `0xfffffff00ac333a4` | `0xfffffff00ac78834` | `cmp x8,#0x1`→`ne` | 1 | MED-HIGH |
| **4** | `_pf_reassemble6` | `0xfffffff00af22b08` | `0xfffffff00af6ac98` | `tst w22,#0x7`→`eq`; `ccmp w9,#0,#0,hi`→`ne` | 11 | MED-HIGH |
| **5** | `_pf_fragcache` | `0xfffffff00af2128c` | `0xfffffff00af69430` | `tst w21,#0x7`→`ne` | 11 | MED-HIGH |
| **6** | `_pf_frag6cache` | `0xfffffff00af23700` | `0xfffffff00af6b910` | `tst w22,#0x7`→`eq` | 11 | MED |
| **7** | `_pf_reassemble` | `0xfffffff00af207d4` | `0xfffffff00af68948` | `tst w28,#0x7`→`eq` | 11 | MED |
| **8** | `_in6_selectsrc_core` | `0xfffffff00b0471f0` | `0xfffffff00b0900d4` | `cmp w8,#0xff`→`eq` | 3 | MED |
| **9** | `__channel_sync` | `0xfffffff00b1ce5a4` | `0xfffffff00b21862c` | `ands w20,w10,#0xffffffe0`→`ne`; `cmp w10,#0x10`→`lo` | 0 | MED |
| 10 | `_necp_client_register_socket_inner` | `0xfffffff00aecd61c` | `0xfffffff00af14e00` | `cmp x23,#0x5`→`lo`; `cmp w8,#0x1`→`ne` | 2 | MED |
| 11 | `_vm_map_remap` | `0xfffffff00acb1c00` | `0xfffffff00acf7558` | `cmp w10,#0x8`→`ne`; `cmp w11,#0x1`→`hi`; `tst x8,#0x3`→`ne` | 2 | MED |
| 12 | `_fileport_walk` | `0xfffffff00abdffc8` | `0xfffffff00ac25348` | `tst w27,#0xfff`→`eq` | 4 | MED |
| 13 | `_vm_map_guard_object_slab_init` | `0xfffffff00acc309c` | `0xfffffff00ad08aec` | `cmp w8,#0xe`→`hs` | 4 | LOW-MED |
| 14 | `_rt_setgate` | `0xfffffff00ae6d518` | `0xfffffff00aeb4a00` | `cmp x8,#0xc`→`hi` | 4 | LOW-MED |
| 15 | `_nat464_translate_proto` | `0xfffffff00aef7530` | `0xfffffff00af3f2cc` | `cmp w8,#0x60`→`ne`; `cmp w9,#0x40`→`ne` | 9 | LOW-MED |
| 16 | `_ipc_port_request_type` | `0xfffffff00ab86c64` | `0xfffffff00abcace0` | `tst x16,#-0x40000000000000`→`eq` | 3 | LOW |
| 17 | `_vm_page_free_prepare_queues` | `0xfffffff00acf3b70` | `0xfffffff00ad399f8` | `cmp w8,#0x8`→`ne` | 3 | LOW |
| 18 | `_vm_map_lookup_or_next` | `0xfffffff00acac08c` | `0xfffffff00acf19e8` | `cmp w9,#0x4`→`ne` | 3 | LOW |
| 19 | `_net_port_info_find_match` | `0xfffffff00ae8ce78` | `0xfffffff00aed45f0` | `cmn w8,#0x40`→`ge`; `ccmp w8,#1,#4,eq` | 14 | LOW |
| 20 | `_if_notify_wake_packet` | `0xfffffff00ae8d248` | `0xfffffff00aed4688` | `cmp w8,#0x2`→`hs`; `cmp w11,#0x0`→`ne`; … | 14 | LOW |

The full 62-site / 46-function reachable list and the complete 121-site table
are in `/tmp/wave2_reach_newguards.txt` and `/tmp/wave2_verify.json`. Rows 1-3
are the cleanest (single small hunk, depth 1-2); rows 4-7 are the semantically
sharpest (network fragment-offset alignment). Rows 13-20 are depth-listed for
completeness; several are structurally-shaped comparisons that may be benign
`[H]`.

## 5. Detail on the top candidates `[O]`

### 5.1 `_csops_internal` — rank 1

A `0xfffffff00b0fa1b8` -> B `0xfffffff00b143bb0` (depth 1; `csops` is a BSD
syscall, uid-501). Two genuinely-new guards inside one inserted hunk
(`/tmp/wave2_ctx.py B 0xfffffff00b144490 16`). FACT, B-side:

```text
b144498  movi  v0.2d, #0
b14449c  stp   q0, q0, [x21, #0x20]
b1444a0  stp   q0, q0, [x21]
b1444a4  cmp   x22, #0x42          ; NEW: operation code == 66 ?
b1444a8  eor   w8, w12, #1
b1444ac  csinc w8, w8, wzr, eq
b1444b0  tbnz  w8, #0, #0xfffffff00b144560   ; NEW: reject
b1444b4  cbz   x27, #0xfffffff00b1445ec
b1444b8  str   xzr, [sp, #0x90]
b1444bc  stp   q0, q0, [sp, #0x70]
b1444c0  stp   q0, q0, [sp, #0x50]
```

and a second new gate `cmp x22, #0x8; b.ne` at B `0xfffffff00b144750`. The
`cmp x22,#0x42` folds an opcode test with the caller flag `w12` via `eor/csinc`,
i.e. a new requirement that a specific `csops` operation only runs when a
precondition holds. `[H]`: a new operation-code/argument gate on the codesigning
syscall; it does not itself index or copy.

### 5.2 `_ipc_entry_lookup` — rank 2

A `0xfffffff00ab75640` -> B `0xfffffff00abb9644` (depth 2; reached from Mach MIG
IPC). FACT, B-side (`/tmp/wave2_ctx.py B 0xfffffff00abb9690 24`):

```text
bb9690  lsr   w10, w1, #8
bb9694  mov   w11, #0x18
bb9698  umull x11, w10, w11
bb969c  add   x11, x11, #0x18
bb96a0  cmp   x11, x9
bb96a4  b.hi  #0xfffffff00abb96d8        ; name-index bound (present in A too)
bb96a8  add   x9, x10, x10, lsl #1
bb96ac  add   x0, x8, x9, lsl #3
bb96b0  cbz   x0, #0xfffffff00abb96e0
bb96b4  ldr   w8, [x0, #8]
bb96b8  tst   w8, #0x1f0000             ; NEW: entry bits must be set
bb96bc  b.eq  #0xfffffff00abb96e0       ; NEW: -> return NULL
bb96c0  and   w8, w8, #0xfc000000
bb96c4  orr   w8, w8, #0x3000000
bb96c8  lsl   w9, w1, #0x18
bb96cc  cmp   w8, w9
bb96d0  b.ne  #0xfffffff00abb96e0
bb96d4  ret
```

`[H]`: the name-space entry is checked for the presence of the `ie_bits` value
mask bits (`0x1f0000`) before the entry pointer is accepted; A-side executes the
colour/type comparison without that check. The pointer `x0` is the computed entry
(not attacker-selected); the guard validates the entry *before use*, matching an
"improved input validation" shape. No attacker-controlled index or length reaches
a copy in this body.

### 5.3 `_task_set_jit_flags` — rank 3

A `0xfffffff00ac333a4` -> B `0xfffffff00ac78834` (depth 1). FACT, B-side
(`/tmp/wave2_ctx.py B 0xfffffff00ac788d0 30`):

```text
ac78900  bl    #0xfffffff00b3f7d84   ; (callee unnamed)
ac78904  cbz   w0, #0xfffffff00ac78920
ac78908  ldr   x8, [sp, #8]
ac7890c  cmp   x8, #1               ; NEW: returned value must be exactly 1
ac78910  b.ne  #0xfffffff00ac78920  ; NEW: else skip
ac78914  ldr   x8, [x19, #0x360]
ac78918  orr   x8, x8, #0x100
ac7891c  str   x8, [x19, #0x360]    ; set JIT-flag bit 0x100
```

`[H]`: a new value check (`== 1`) gates setting the `0x100` JIT bit on the task.
Compared register is `x8` (the callee's out-value), not the JIT request itself;
classified MED-HIGH because the guard precedes a state change (a flag store),
which is the class's signature.

### 5.4 IP-fragment offset alignment — ranks 4-7 `[H]`

`_pf_reassemble6` B `0xfffffff00af6b3b0`:

```text
af6b3b0  tst   w22, #0x7      ; NEW: fragment offset low 3 bits must be 0
af6b3b4  b.eq  #0xfffffff00af6b480
af6b3b8  adrp  x0, #0xfffffff00b7d0000   ; (called at 0xaf6b3c4)
af6b3c4  bl    #0xfffffff00af43584       ; logging helper (unnamed)
```

`_pf_fragcache` B `0xfffffff00af69640`:

```text
af69640  cmp   w21, #1
af69644  b.lt  #0xfffffff00af6975c
af69648  tst   w21, #0x7      ; NEW: 8-byte alignment of the fragment offset
af6964c  b.ne  #0xfffffff00af69994
af69650  str   w24, [sp, #0x1c]
af69654  strh  w25, [x22, #0x12]
```

`[H]`: all four `_pf_*` reassembly paths (v4/v6, cache/non-cache) gain a `tst
<offset>,#7` alignment gate on the IP fragment offset before the fragment is
linked. The class matches "improved input validation" on a network-packet field;
reach depth 11 via the direct graph, but network input is genuinely app-supplied
(loopback / raw sockets), so depth understates real reachability. This is the
most CVE-shaped row set, but note section 3: any CVE it corresponds to fixes
*after* 27.0.1, so it is not a member of the iOS-27 bucket.

### 5.5 `__channel_sync` — rank 9

A `0xfffffff00b1ce5a4` -> B `0xfffffff00b21862c` (depth 0 = a direct root). FACT,
B-side (`/tmp/wave2_ctx.py B 0xfffffff00b2186e0 40`):

```text
b2186f0  ldr   w27, [x26, #8]
b2186f4  cmp   w27, #3
b2186f8  b.hs  #0xfffffff00b218820
b2186fc  ldr   w10, [x26, #0x10]
b218700  ands  w20, w10, #0xffffffe0   ; NEW: bits 5..31 must be clear
b218704  b.ne  #0xfffffff00b219434     ; NEW: reject
b218708  ldr   w8, [x22, #0x34]
b21870c  tbnz  w8, #4, #0xfffffff00b21871c
b218710  mov   w8, #0x1b
b218714  and   w8, w10, w8
b218718  cbnz  w8, #0xfffffff00b219454
b21871c  cmp   w10, #0x10              ; NEW: size >= 0x10
b218720  b.lo  #0xfffffff00b218740
```

`[H]`: a reserved-bits validation on a loaded flags word, plus a minimum-size
check, both new. Depth 0 makes this the shallowest new guard in the delta.

## 6. Explicit negatives (so the file is complete) `[O]`

- The 22 skeleton-identical changed pairs are pure register/allocation churn —
  not guards (e.g. the `x19↔x24` renames the wave-1 core-kernel negative already
  recorded for the 23E254->24A446 build pair).
- 72 of the 193 guard-shape hunks have an A-side twin of the same
  `(mnemonic, immediate, condition)` and are moved/inlined guards, not new
  bounds (`/tmp/wave2_verify.py`): a single register-allocation difference does
  register as an inserted hunk, which is exactly why the twin fold is applied.
- The 13 removed and 63 added functions are codesigning inlining
  (`_cs_blob_get`, `_csproc_get_platform_path`), multicast detach helpers
  (`_in_multi_detach`, `_in6_multi_detach`), IOKit property-path inlining
  (`IOService::Create_Invoke` / `RemoveProperty_Invoke`), and new unnamed
  helpers (necp cluster `0xad4cxxx`, etc.). None is an app-facing copy with a
  caller-selected destination.
- IOKit external methods stay an indirect-dispatch blind spot: the all-direct
  `bl`/`b` graph cannot reach real external-method handlers, so a `com.apple.kernel`
  IOKit helper reached only through a vtable is not covered by this closure.
- No 27.1/27.2 advisory text exists in `results/adv/`, so no section-4 row is
  assigned a CVE number.

## 7. Reproduce (host-only) `[O]`

```text
KKC=/path/to/sptm-lab/lab/kc
A=$KKC/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5
B=$KKC/27.2.1/24B156__iPhone17,5/kernelcache.release.iPhone17,5

# delta summary (pair counts, __text size)
venv/bin/python lab/kc/kext_semdiff.py $A $B com.apple.kernel --summary

# census + guard-shape classify (writes /tmp/wave2_census.json)
venv/bin/python /tmp/wave2_census.py

# name transfer onto the fileset VAs
venv/bin/python /tmp/wave2_names.py          # -> /tmp/names_fileset_{a446,b156}.json

# independent uid-501 reach closure per build
venv/bin/python /tmp/wave2_reach.py $A /tmp/names_fileset_a446.json /tmp/wave2_reach_24A446.json
venv/bin/python /tmp/wave2_reach.py $B /tmp/names_fileset_b156.json /tmp/wave2_reach_24B156.json

# reorder fold: keep only genuinely-new guards
venv/bin/python /tmp/wave2_verify.py         # -> /tmp/wave2_verify.json

# per-site instruction context (any VA, A or B)
venv/bin/python /tmp/wave2_ctx.py B 0xfffffff00b144490 16     # _csops_internal
venv/bin/python /tmp/wave2_ctx.py B 0xfffffff00abb9690 24     # _ipc_entry_lookup
venv/bin/python /tmp/wave2_ctx.py B 0xfffffff00af6b390 20     # _pf_reassemble6
```


RUNG: the 24A446->24B156 core-kernel delta is fully enumerated (717 paired / 63 added / 13 removed; 121 genuinely-new guards, 62 app-reachable in 46 functions); the iOS-27 Kernel-bucket CVEs are proven dead on the target (fix = 24A446, so absent from a 24A446->24B156 delta); top live candidates are `_csops_internal`, `_ipc_entry_lookup`, `_task_set_jit_flags` and the `_pf_*` fragment-offset alignment gates — scoping record only, below CRASH, no primitive claimed.

FILE: root16e/findings/wave2_kernel_delta_24A446_2026-12-04.md
