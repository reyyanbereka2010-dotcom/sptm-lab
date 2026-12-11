# Anonymous core-kernel row naming — iOS 27.0.1 (24A446) → 27.2 (24B119)

Date: 2026-11-24. Scope: the 77 rows of
`results/scanner_eval_2026-11-10/candidate_triage.csv` with
`verdict=unresolved`, no `files` evidence and empty `name_a`/`name_b`
(the fully anonymous rows; all 77 are in `com.apple.kernel` `__TEXT_EXEC`).

Method (oracle): cross-reference against the symbolized x86_64 macOS kernel
`/System/Library/Kernels/kernel` (24,399 nm symbols; the arm64e
`kernel.release.t60xx` builds only export ~6,950 symbols and were not useful).
Per iOS row the following was mined and matched into the macOS kernel:

1. **String references** (adrp+add / adrp+ldr / adr, plus one level of
   pointer indirection) resolved against the 24A446 cstrings and looked up in
   the macOS image; every mac reference was attributed to its containing
   function using a start set = nm symbols + call targets + validated
   `push rbp; mov rbp,rsp` prologues (31,859 entries), then RIP-relative
   disp32 scans with per-hit capstone verification.
2. **64-bit constants** materialised with movz/movk (`lsl` shifts parsed) —
   method-ID / magic values compared against mac `movabs`-style encodings.
3. **Known-name call targets** (names from the 425-row candidate table and an
   in-image trap/vtable symbol map, `kernel-24A446.decompressed.symbols.json`).
4. XNU source (apple-oss-distributions, tag xnu-12377.121.6 / main) was used
   as *confirmation* for a handful of rows (pktap/iptap, vm_mem_bootstrap,
   vm_compressor_set_size).

A name match is a hypothesis. Nothing here is proof of a vulnerability or a
CVE attribution. This report modifies no file other than itself.

Legend — confidence: **H** = unique self-name string or unique constant set,
matched in the mac twin with consistent code shape; **M** = strong but indirect
(inlined on macOS, size/order inference); **L** = single weak anchor.

## Main table (77 rows)

| ios_a VA | subsystem (best effort) | klass | proposed name | oracle address | evidence | conf |
|---|---|---|---|---|---|---|
| 0xfffffff00a203c5c | mach/task (near thread trap area) | behavioral | *unnamed* | — | no strings; 4 calls; no mac constant hits | — |
| 0xfffffff00a2392c8 | mach-ipc | behavioral | `host_set_special_port` | `_host_set_special_port` 0xffffff80002789b0 | string `com.apple.private.xpc.launchd.event-monitor` → mac ref +0x63; n=105 vs mac ~86 | M |
| 0xfffffff00a2421f4 | mach-ipc | behavioral | `set_exception_ports_validation` | `_set_exception_ports_validation` 0xffffff8000281c50 | strings `com.apple.private.set-exception-port` + `only-one-exception-port` (both ref'd inside that mac function at +0xf8/+0x172) | M |
| 0xfffffff00a28f71c | task/proc | behavioral | `task_set_jit_flags` | `_task_set_jit_flags` 0xffffff80002cc0a0 | string `com.apple.security.fatal-exceptions` → mac ref +0xa; n=52 vs mac ~46 | M |
| 0xfffffff00a30c7fc | vm | behavioral | `vm_map_remap` | `_vm_map_remap` 0xffffff80003489b0 | self-name string `vm_map_remap` → mac +0x630; os_log `%s: downgrading VM entry [%p, %p) from JIT to non-JIT` → same function +0x629 | H |
| 0xfffffff00a343268 | Dext/Xio area | behavioral | *unnamed* | — | no strings; 1 call | — |
| 0xfffffff00a369abc | Dext/Xio area | behavioral | *unnamed* | — | no strings; 1 call | — |
| 0xfffffff00a369b3c | Dext/Xio area | behavioral | *unnamed* | — | no strings; 2 calls | — |
| 0xfffffff00a42f958 | vfs | behavioral | `fsctl_internal` | inlined in `_fsctl` 0xffffff80004b1480 | self-name string `fsctl_internal` + `com.apple.private.kernel.set-package-extensions` + `mtmfs`; mac refs inside `_fsctl` (+0xb4b…+0xd94, i.e. inlined there) | M |
| 0xfffffff00a493928 | vfs/bsd | behavioral | *unnamed* | — | no strings; 134 insns (twin of next row) | — |
| 0xfffffff00a493f20 | vfs/bsd | behavioral | *unnamed* | — | no strings; 134 insns | — |
| 0xfffffff00a4ffc70 | necp | behavioral | `necp_get_new_agent_id` | static; inlined in `_necp_session_open` 0xffffff8000586190 | self-name string `necp_get_new_agent_id` → mac refs +0x5232/+0x89cf | M |
| 0xfffffff00a507dec | necp | behavioral | `necp_application_find_policy_match_internal` | `_necp_application_find_policy_match_internal` 0xffffff8000596fc0 | self-name string + `euuid`/`uuid` os_log + `com.apple.private.necp.match` etc.; 87 mac refs land in that symbol | M/H |
| 0xfffffff00a50fd04 | necp | behavioral | `necp_socket_check_policy` | inlined in `_necp_application_find_policy_match_internal` | self-name string + 42 `NECP_KERNEL_CONDITION_*` strings; all mac refs are inside the app-match function (inlined) | M |
| 0xfffffff00a512db8 | necp | behavioral | `necp_socket_find_policy_match` | `_necp_socket_find_policy_match` 0xffffff80005a3e90 | self-name string + `DATA-TRACE`/`RESULT - …` strings; 96 mac refs inside that symbol | H |
| 0xfffffff00a514c20 | necp | behavioral | *unnamed* (NECP entitlement helper; mac static @0xffffff80005a7070) | — | entitlement strings `com.apple.private.necp.match`, `CaptiveNetworkPlugin`; 2 consts (`0x1034001f8`, `0xa00000800`) also in mac static 0x5a7070 | — |
| 0xfffffff00a52a0dc | necp | behavioral | `necp_client_add` | static (near `_necp_client_action` 0xffffff8000529c28) | self-name string `necp_client_add` + `necp_client_add cannot add more clients` | M |
| 0xfffffff00a53c8e4 | necp | behavioral | *unnamed* | — | near `_necp_match_policy` +0x130c; no strings/const hits | — |
| 0xfffffff00a55a934 | pf | behavioral | *unnamed* | — | near `_pf_nat64_ipv6` +0x3aec; no strings | — |
| 0xfffffff00a573d5c | pf | behavioral | *unnamed* | — | between `_pf_normalize_tcpopt` and `_pbuf_resize_segment` | — |
| 0xfffffff00a63a1ac | flow_divert | behavioral | *unnamed* | — | between `_flow_divert_init` and `_flow_divert_ctloutput` | — |
| 0xfffffff00a63b4f0 | flow_divert | behavioral | *unnamed* | — | same region | — |
| 0xfffffff00a677e50 | net (bsd) | behavioral | *unnamed* | — | no strings | — |
| 0xfffffff00a67e3a0 | net (bsd) | behavioral | *unnamed* | — | no strings | — |
| 0xfffffff00a6b9328 | netinet6 | behavioral | `nd6_lookup_ipv6` | `_nd6_lookup_ipv6` 0xffffff80007520c0 | self-name string + `nd6_lookup_ipv6:  qset_id=%lld`; mac refs +0x1ee/+0x2aa/+0x31e | H |
| 0xfffffff00a6bdb98 | netinet6 | behavioral | `nd6_dad_na_input` | static; adjacent to `_nd6_na_input` 0xffffff8000754d70 | self-name string; mac refs in the static function right after `_nd6_na_input` | M |
| 0xfffffff00a6ceb04 | netinet6 | behavioral | *unnamed* | — | near `_rt6_deleteroute` -0xeac; 66 insns | — |
| 0xfffffff00a74b788 | bsd syscall | behavioral | `csops` (shared csops/csops_audittoken body) | iOS-side thunks: `csops` @0xa74b76c and `csops_audittoken` @0xa74c628 both `b` here | both syscall thunks branch into this function (csops passes x4=0, audittoken passes x4=[uap+0x20]); argument validation and copyin confirmed in body | H |
| 0xfffffff00a758078 | bsd syscall | behavioral | `sigaction` | exact name at this VA in the in-image symbol map | exact symbol match + signal-number validation (`w19 in [0x20..0x3e]` else 9/0x11) and 16-byte copyin | H |
| 0xfffffff00a77654c | bsd/memorystatus | behavioral | *unnamed* | — | 51 insns; no strings | — |
| 0xfffffff00a7a58d0 | **tty/pty** | behavioral | *unnamed* (tty/pty region; between `_ptmx_kqops_event` and `_ubc_upl_abort_range`) | — | 110 insns, 12 calls; no strings/const hits; A+B both place it between the same anchors | — |
| 0xfffffff00a90f35c | IOKit (DriverKit RPC) | behavioral | `IOService::_Dispatch` | `__ZN9IOService9_DispatchEPS_5IORPC` 0xffffff80009b2e10 | **56** distinct 64-bit method-ID constants (e.g. 0xc21228652ff536ae) match the mac function only | H |
| 0xfffffff00a920824 | IOKit (DriverKit RPC) | behavioral | `IODMACommand::_Dispatch` | `__ZN12IODMACommand9_DispatchEPS_5IORPC` 0xffffff80009c92f0 | 5 distinct constants; data ref `IOMemoryDescriptor::gMetaClass` | M/H |
| 0xfffffff00aa091d8 | IOKit/SPTM (IOSK*) | behavioral | `IOSKMapper::initWithTask` (candidate) | static body @ ~0xffffff8000a8c4e3 | string `initWithTask` → mac `__ZN10IOSKMapper12initWithTaskEP4taskP9IOSKArena` region; data refs IOSKRegion/IOSKRegionMapper/IOServiceMessageUserNotification | L |
| 0xfffffff00aa75b08 | vm (compressor) | behavioral | `vm_compressor_set_size` | `_vm_compressor_set_size` 0xffffff8000afd880 | both boot-arg names `vm_compressor_segment_buffer_size` and `kern.compressor_pool_multiplier` are parsed inside that function in XNU source; const 0x28f5c28f5c28f5d matches it | M/H |
| 0xfffffff00aa7632c | vm bootstrap | behavioral | `vm_mem_bootstrap` | static (mac refs scattered by inlining) | log sequence strings `vm_page_bootstrap`, `zone_bootstrap`, `vm_object_bootstrap`, `vm_map_init`, `kmem_init`, `vm_fault_init` exactly match `vm_mem_bootstrap()` in xnu `osfmk/vm/vm_init.c` | H |
| 0xfffffff00a582484 | **pktap/iptap (BPF taps)** | **lifetime** | `iptap_tap_callback` | static @ 0xffffff8000623650 (size ~0x150) | self-name string `iptap_tap_callback` + `%s: if_softc is NULL for ifp %s`; matches `iptap_tap_callback()` source (per-DLT refcounts + OSAddAtomic + VERIFY) | H |
| 0xfffffff00a5836a4 | **pktap/iptap (BPF taps)** | **lifetime** | `pktap_tap_callback` | static @ 0xffffff8000624820 (size ~0xe0) | self-name string `pktap_tap_callback` + `%s: if_softc is NULL for ifp %s`; matches `pktap_tap_callback()` source | H |
| 0xfffffff00a21b360 | **mach-ipc** | unknown | *unnamed* — ipc-entry/IPC-table walker (PAC'd `ipc_entry` 0x18-stride walk) | — | 0x18-stride table indexed by `port_name >> 8`; `autda` PAC pointers; neighbors `_ipc_port_dnnotify` and `_mach_port_dnrequest_info` | — |
| 0xfffffff00a236f14 | mach-ipc | unknown | `ipc_is_valid_exception_port` (probable) | `_ipc_is_valid_exception_port` 0xffffff8000276590 | string `com.apple.private.set-exception-port`; n=83 vs mac 71 insns | L |
| 0xfffffff00a3010f8 | mach/task | unknown | *unnamed* | — | near `_os_ref_release_live_locked` +0x5254; no strings | — |
| 0xfffffff00a32ca84 | task/proc | unknown | *unnamed* | — | no strings | — |
| 0xfffffff00a33409c | Dext/Xio | unknown | *unnamed* | — | B-side lands next to `_Xio_catalog_send_data`/`_Xio_iterator_is_valid` | — |
| 0xfffffff00a334eb4 | Dext/Xio | unknown | *unnamed* | — | B-side next to `_Xio_connect_method_scalarI_structureO` | — |
| 0xfffffff00a33bd80 | Dext/Xio | unknown | *unnamed* | — | no strings; 420 insns | — |
| 0xfffffff00a33c410 | Dext/Xio | unknown | *unnamed* | — | 75 insns | — |
| 0xfffffff00a33c53c | Dext/Xio | unknown | *unnamed* | — | 10 insns | — |
| 0xfffffff00a36dea4 | Dext/Xio | unknown | *unnamed* | — | 69 insns | — |
| 0xfffffff00a45a1ec | vfs/bsd | unknown | *unnamed* | — | 39 insns | — |
| 0xfffffff00a464088 | vfs/bsd | unknown | *unnamed* | — | 169 insns | — |
| 0xfffffff00a498c38 | bsd net (dlil) | unknown | `dlil_ifaddr_bytes` | `_dlil_ifaddr_bytes` 0xffffff800051a950 | string `net.link.addr` → mac ref +0x44; `sockaddr_dl` field decoding (sdl_type/+4, nlen/+5, alen/+6); n=57 vs mac ~45–57 | M |
| 0xfffffff00a582c10 | pktap/droptap | unknown | *unnamed* (pktap region, after `_droptap_detach`) | — | 370 insns; no strings | — |
| 0xfffffff00a586fb8 | pktap/droptap | unknown | *unnamed* (968-insn fn, twin of 0x…882a8; no calls) | — | no strings; part of a duplicated (968,22,46,10) cluster | — |
| 0xfffffff00a587ed8 | pktap/droptap | unknown | *unnamed* (cluster helper) | — | 22 insns | — |
| 0xfffffff00a588194 | pktap/droptap | unknown | *unnamed* (cluster helper) | — | 46 insns | — |
| 0xfffffff00a58824c | pktap/droptap | unknown | *unnamed* (cluster helper) | — | 10 insns | — |
| 0xfffffff00a5882a8 | pktap/droptap | unknown | *unnamed* (twin of 0x…86fb8) | — | 968 insns | — |
| 0xfffffff00a5891c8 | pktap/droptap | unknown | *unnamed* (cluster helper) | — | 22 insns | — |
| 0xfffffff00a589484 | pktap/droptap | unknown | *unnamed* (cluster helper) | — | 46 insns | — |
| 0xfffffff00a58953c | pktap/droptap | unknown | *unnamed* (cluster helper) | — | 10 insns | — |
| 0xfffffff00a773cec | bsd | unknown | *unnamed* | — | 33 insns | — |
| 0xfffffff00a77523c | bsd/memorystatus | unknown | *unnamed* — memorystatus permission gate (checks `com.apple.private.memorystatus`) | — | entitlement check via PAC'd call + EINVAL unless `arg3+0x30 != 0`; near `_memorystatus_control`/`memorystatus_available_memory` | — |
| 0xfffffff00a79d3d8 | **tty/pty** | unknown | *unnamed* — large tty-zone function (1414 insns, 91 calls) between `work_interval_ctl` and `_ptsstop` | — | no strings; A+B both keep it between `work_interval_ctl`-area and `_ptsstop` | — |
| 0xfffffff00a81ecec | **skywalk (kernel MIG)** | unknown | `__channel_open` | `___channel_open` 0xffffff80008c9220 | exact name in the in-image trap/kernel-MIG symbol table at this VA; monotonic `__channel_*` sequence (open→get_info→sync→get_opt→set_opt); own name string in assert path; MIG args (copyin struct + uuid compare) | M/H |
| 0xfffffff00a846220 | **skywalk (kernel MIG)** | unknown | `__nexus_open` | `___nexus_open` 0xffffff80008eefc0 | same (monotonic `__nexus_*` sequence) | M/H |
| 0xfffffff00a8844b4 | IOKit | unknown | *unnamed* | — | 105 insns | — |
| 0xfffffff00a88890c | IOSK/SPTM | unknown | *unnamed* (IOSKRegionMapper-adjacent) | — | data refs `IOSKRegionMapper::gMetaClass+0x28/+0x2a` | — |
| 0xfffffff00a891d40 | IOKit | unknown | *unnamed* | — | 458 insns | — |
| 0xfffffff00a911bf4 | IOKit (DriverKit RPC) | unknown | *unnamed* (a `_Dispatch` in the same cluster; not pinnable) | — | data ref `OSDictionary::gMetaClass`; 68 insns; cluster neighbors `*_Dispatch` | — |
| 0xfffffff00a911e44 | IOKit (DriverKit RPC) | unknown | *unnamed* (cluster) | — | 40 insns | — |
| 0xfffffff00a914ccc | IOKit (DriverKit RPC) | unknown | `IOExtensiblePaniclog::_Dispatch` | `__ZN20IOExtensiblePaniclog9_DispatchEPS_5IORPC` 0xffffff80009bac40 | 7 constants match only that function; strings `Extensible paniclog not supported` ×6 match its 6 handlers | H |
| 0xfffffff00a9161e0 | IOKit (DriverKit RPC) | unknown | `IOUserClient::_Dispatch` | `__ZN12IOUserClient9_DispatchEPS_5IORPC` 0xffffff80009bc4b0 | 5 constants; ctor of `OSAction_IOUserClient_KernelCompletion` is the next function | M/H |
| 0xfffffff00a916488 | IOKit (DriverKit RPC) | unknown | *unnamed* (cluster) | — | data refs `IOMemoryDescriptor/OSAction/OSData::gMetaClass`; 152 insns | — |
| 0xfffffff00a91eb78 | IOKit (DriverKit RPC) | unknown | `IOEventLink::_Dispatch` | `__ZN11IOEventLink9_DispatchEPS_5IORPC` 0xffffff80009c6740 | 2/6 constants match only it; data ref `IOUserClient::gMetaClass` | M |
| 0xfffffff00a91f5b8 | IOKit (DriverKit RPC) | unknown | `IOWorkGroup::_Dispatch` | `__ZN11IOWorkGroup9_DispatchEPS_5IORPC` 0xffffff80009c7630 | 2/6 constants match only it; data ref `IOUserClient::gMetaClass` | M |
| 0xfffffff00aa31398 | IOKit | unknown | *unnamed* | — | 77 insns | — |
| 0xfffffff00aa5bfb0 | IOKit | unknown | *unnamed* | — | 152 insns | — |

Rows named (any confidence): **29 / 77**. High confidence: **10**.

## Priority flags (as requested)

* **lifetime / refcount-shaped (highest priority):**
  * `iptap_tap_callback` — 0xfffffff00a582484 (klass *lifetime*)
  * `pktap_tap_callback` — 0xfffffff00a5836a4 (klass *lifetime*)
  Both are the BPF packet-tap DLT-attach/detach callbacks that maintain
  per-softc DLT counts and the global `*_total_tap_count` via atomics; both
  were **rewritten** in 27.2 (see below).
* **tty/pty:** 0xfffffff00a7a58d0 and 0xfffffff00a79d3d8 (both unnamed; the
  named neighbours `_ptsstop`/`_ptsstart`/`_ptcselect`/`_ptmx_kqops_*` were
  codegen-only and eliminated by the scanner).
* **workqueue/workgroup:** `IOWorkGroup::_Dispatch` — 0xfffffff00a91f5b8
  (this is the DriverKit *workgroup* RPC dispatcher, not the kernel
  workqueue; no anonymous workqueue rows were found in this set).
* **mach-ipc:** 0xfffffff00a21b360 (ipc-entry/IPC-table walker, unnamed),
  `__channel_open` 0xfffffff00a81ecec / `__nexus_open` 0xfffffff00a846220
  (skywalk kernel-MIG routines over mach ports), plus exception-port handling
  rows `set_exception_ports_validation` / `ipc_is_valid_exception_port`.

## Ranked: rows most likely to be a UAF / lifetime fix

Ranked by (a) lifetime-shaped code, (b) the A→B change being *inside* the
lifetime logic, (c) locality to the CVE-2026-65350 hypotheses. None of this is
a CVE attribution.

1. **`iptap_tap_callback` 0xfffffff00a582484 → 0xa5c4280** — the whole body is
   refcount accounting: per-softc `iptap_dlt_raw_count`/`_pkttap_count` at
   `[softc+0x14]/[+0x18]`, global `iptap_total_tap_count`, inline
   `VERIFY(total >= 0)` hooks. The 27.2 version restructures these paths and
   adds a second global counter plus extra saturation/underflow assertion
   paths. This is the only anonymous row whose *entire purpose* is a counted
   lifetime, and its delta is exactly in that logic.
2. **`pktap_tap_callback` 0xfffffff00a5836a4 → 0xa5c554c** — sibling of #1
   (`pktap_total_tap_count`); same restructured shape.
3. **0xfffffff00a79d3d8 (unnamed, tty/pty zone)** — 1414-insn function in the
   pty region whose A→B delta is purely behavioral; tty/pty is the classic
   kernel-UAF hunting ground and the function is large enough to hold
   teardown logic. Cannot be named from the oracle.
4. **0xfffffff00a21b360 (unnamed, mach-ipc)** — PAC'd `ipc_entry`-table walk
   (0x18-stride, `port_name >> 8` indexing) between `ipc_port_dnnotify` and
   `mach_port_dnrequest_info`; lifetime-shaped table traversal. Cannot be
   named from the oracle.
5. **`necp_client_add` 0xfffffff00a52a0dc** — client-list insertion with a
   "cannot add more clients" cap and observers; list-lifetime adjacent, but
   NECP was already the 112507 lead, not 65350.
6. *(context)* The 27.0.1→27.2 delta around the tap callbacks is the only
   anonymous-row change that touches decrement/underflow guards; the earlier
   IGMP/MLD deferral hypothesis (`igi_relinmhead`/`igmp_flush_relq`,
   `in_multi`) does not correspond to any of these 77 anonymous rows.

## Method notes / caveats

* The x86_64 mac kernel carries only external symbols (19,202 `T`), no
  statics; static twins were attributed with a prologue+call-target start set.
  Holed attribution is therefore approximate; every table entry above lists
  the concrete anchor so it can be re-checked.
* Inlining differences dominate the residual: several rows (e.g.
  `necp_socket_check_policy`, `fsctl_internal`, `nd6_dad_na_input`,
  `necp_get_new_agent_id`) are separate iOS functions that macOS inlines into
  their callers, so the "oracle address" is the containing mac symbol.
* The mac oracle is macOS 27.2.x; iOS A-side is 27.0.1. Names were transferred
  on the assumption that symbol *identity* is stable across that gap; the tap
  callbacks and vm functions were additionally confirmed against XNU source.
* 48 of 77 rows remain unnamed; most are IOKit/Dext/Xio, pktap, pf, flow_divert
  and IOSK functions with no strings and no constants recoverable by this
  oracle. Their subsystem hints above come from neighbouring named rows
  (LC_FUNCTION_STARTS order in both builds) and named call targets only.

### Artifacts (scratch, not in repo)

Workspace copies used: row scan with strings/adr/indirect/consts
(`a_rows_scan3.json`), mac oracle (`mac_oracle.py`), mac start set
(`mac_starts3.pkl`), constant matcher (`constmatch2.json`), string-ref batch
(`mac_refs.json`-family), per-row analysis (`analyzed2.json`).
