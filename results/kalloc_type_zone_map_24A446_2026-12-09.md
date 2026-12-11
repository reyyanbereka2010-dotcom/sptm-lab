# kalloc_type zone map — `KT_DATA_ONLY` co-tenant geometry (iPhone17,5 / 24A446)


## 1. Method and validation [O]

Scanned every 8-byte offset of the raw file for a `kalloc_type_view`: a chained pointer whose low 32 bits = `VA - base` resolving to a `site.` string, with `kt_flags` (u32) and `kt_size` (u32) at `+0x18`/`+0x1c` from the pointer (`+0x28`/`+0x2c` from the view base).

**Layout anchor (source):** `struct kalloc_type_view` = `struct zone_view` (4 ptr = `0x20`) + `kt_signature` + `kt_flags` + `kt_size` + 2 zone ptrs = `0x40` — matches the observed stride. **Empirical anchor:** six independently-known IOSurface sizes parse back exactly (`Root 0x4a0`, `NotifyRequest 0x60`, `EventNotifierClient 0x20`, `RootUserClient 0x148`, `MemoryPool 0xb0`, `IOSurfaceDescriptorPrivate 0x150`).

> Note: the entries' signature pointers resolve into `__PRELINK_TEXT`, not `__cstring`. A `__cstring`-only check is the false negative that made the summary's `0x8326e18` base look invalid; the base is correct.

## 2. Totals [O]
```text
view entries           : 11298
distinct signatures    : 5359
KT_DATA_ONLY entries   : 1361
KT_DATA_ONLY signatures: 170
KT_DATA_ONLY sizes     : 108
data-only entries owned by app-reachable kexts: 192
```

## 3. Heap/zone policy — verified in source [O]

**3a. Pointer-bearing types (signature zones, WEAKLY wrapped).** `kalloc_type_create_zones_fixed` (kalloc.c) assigns each unique signature to `kt_zones_for_size[j % n_zones_sig]` after a per-boot `kmem_shuffle`, and the budget is far smaller than the signature count. So a pointer-bearing victim's zone is shared with ~10-13 other signatures, chosen at random each boot (`early_random()`-seeded). Generic sprays cannot reach it, but cross-signature typed reclaim can. This is the mechanism already established in `root16e/findings/wave1_zone_reclaim_2026-12-04.md` (§2/§3) — restated here, not re-derived.

**3b. `KT_DATA_ONLY` types (generic data heap — NO signature isolation) [O, source].** The runtime heap selector `kalloc_type_get_heap()` (kalloc.c:2301) routes every data-only view to `GET_KEXT_KHEAP_DATA()` (`kalloc.h:208` = `KHEAP_DATA_BUFFERS`, or `KHEAP_DATA_SHARED` when the `kexts_enroll_data_shared` static key is set), and the comment states the reason verbatim: *"There are kexts that allocate arrays of data types (uint8_t etc.) and use krealloc_data / kfree_data to free it; therefore, until adoption will land, we need to use shared heap for now."* The startup path agrees: `kalloc_type_handle_data_view_fixed()` (kalloc.c:861) assigns `kalloc_zone_for_size(KHEAP_DATA_BUFFERS->kh_zstart, kt_size)`. Generic `kalloc_data_external()` (kalloc.c:2586) uses the **same** `GET_KEXT_KHEAP_DATA()` heap.

**Consequence:** a data-only typed object and a plain `kalloc_data(size)` allocation of the same size land in the **same per-size zone**. Data-only victims are therefore reclaimable by a **generic kernel-data spray** — exactly the channel `wave1_zone_reclaim` §3a reports as blocked. That §3a conclusion holds for its pointer-bearing victims; it does **not** hold for the `KT_DATA_ONLY` class mapped here. The two object classes must be treated separately.

Corroboration in the target binary: the zone-name strings `data.kalloc`, `data_shared.kalloc`, `kalloc.<size>` and `kalloc.type%%u.%%zu` are all present — both families exist on `24A446`.

## 4. App-reachable `KT_DATA_ONLY` types (gadget + co-tenant sets) [O]

| kext | size | signature | signatures sharing the size zone |
| --- | --- | --- | --- |
| `com.apple.driver.AppleH16ANEInterface` | `0x1` | `ANEStatsLogFileManager` | `ADMATransferDescriptorBuilder`, `ANEStatsLogFileManager`, `T`, `tIOUSBHidExpansionData`, `uint8_t` |
| `com.apple.driver.usb.IOUSBHostHIDDevice` | `0x1` | `tIOUSBHidExpansionData` | `ADMATransferDescriptorBuilder`, `ANEStatsLogFileManager`, `T`, `tIOUSBHidExpansionData`, `uint8_t` |
| `com.apple.driver.AppleJPEGDriver` | `0x4` | `RequestHandling` | `ExpansionData`, `RequestHandling`, `SInt32`, `S_AVE_ChkIdx`, `T`, `lck_attr_t`, `lck_grp_attr_t`, `struct IOPMAssertionOptions` |
| `com.apple.iokit.IOUSBHostFamily` | `0x6` | `tExpansionData` | `T`, `tExpansionData` |
| `com.apple.iokit.IOSkywalkFamily` | `0x8` | `kern_nexus_netif_llink_qset_init` | `AVE_RefedMgr`, `AppleThunderboltIPControlCommandState`, `FPSecureTunnelAttr`, `Header`, `T`, `kern_nexus_netif_llink_qset_init`, `struct kern_apfs_reflock` |
| `com.apple.driver.AppleH16CameraInterface` | `0x10` | `sCIspCmdChOisVideoExtendedStrokeSet` | `ACMRequirement`, `BootAction`, `IOTimeSyncService::ExpansionData`, `S_AVE_Time`, `T`, `lck_mtx_t`, `lck_rw_old_t`, `lck_spin_t`, `sCIspCmdChOisVideoExtendedStrokeSet`, `struct CCRingState`, `struct sockaddr_in`, `typeof(*pfioc_src_nodes_un)`, `typeof(*pfioc_states_un)`, `typeof(*pfioc_tokens_un)`, `typeof(*pfioc_trans_un)` |
| `com.apple.driver.AppleLockdownMode` | `0x10` | `ACMRequirement` | `ACMRequirement`, `BootAction`, `IOTimeSyncService::ExpansionData`, `S_AVE_Time`, `T`, `lck_mtx_t`, `lck_rw_old_t`, `lck_spin_t`, `sCIspCmdChOisVideoExtendedStrokeSet`, `struct CCRingState`, `struct sockaddr_in`, `typeof(*pfioc_src_nodes_un)`, `typeof(*pfioc_states_un)`, `typeof(*pfioc_tokens_un)`, `typeof(*pfioc_trans_un)` |
| `com.apple.driver.AppleLockdownMode` | `0x14` | `ACMHandleWithPayload` | `ACMHandleWithPayload`, `KBKeySecureInternal`, `T`, `struct in6_pktinfo` |
| `com.apple.filesystems.apfs` | `0x18` | `j_dstream_id_t` | `T`, `_IOSkywalkPacketPollerParameters`, `j_dstream_id_t`, `j_sibling_map_t`, `pfk_transcriber_state_obj_t`, `struct iofilter`, `typeof(**(&filter))` |
| `com.apple.filesystems.apfs` | `0x18` | `j_sibling_map_t` | `T`, `_IOSkywalkPacketPollerParameters`, `j_dstream_id_t`, `j_sibling_map_t`, `pfk_transcriber_state_obj_t`, `struct iofilter`, `typeof(**(&filter))` |
| `com.apple.filesystems.apfs` | `0x18` | `pfk_transcriber_state_obj_t` | `T`, `_IOSkywalkPacketPollerParameters`, `j_dstream_id_t`, `j_sibling_map_t`, `pfk_transcriber_state_obj_t`, `struct iofilter`, `typeof(**(&filter))` |
| `com.apple.iokit.IOSkywalkFamily` | `0x18` | `_IOSkywalkPacketPollerParameters` | `T`, `_IOSkywalkPacketPollerParameters`, `j_dstream_id_t`, `j_sibling_map_t`, `pfk_transcriber_state_obj_t`, `struct iofilter`, `typeof(**(&filter))` |
| `com.apple.iokit.IOHIDFamily` | `0x1c` | `IOHIDElementPrivateCalibrationData` | `IOHIDElementPrivateCalibrationData`, `struct sockaddr_in6` |
| `com.apple.driver.AppleLockdownMode` | `0x20` | `ACMCredential` | `ACMCredential`, `BufferOffsetParams`, `InputDMAConfiguration`, `PoolStatistics`, `T`, `j_purgeable_tombstone_t`, `pfkur_state_obj_t`, `struct icmp6_filter`, `struct sadb_lifetime`, `struct task_token_data` |
| `com.apple.filesystems.apfs` | `0x20` | `j_purgeable_tombstone_t` | `ACMCredential`, `BufferOffsetParams`, `InputDMAConfiguration`, `PoolStatistics`, `T`, `j_purgeable_tombstone_t`, `pfkur_state_obj_t`, `struct icmp6_filter`, `struct sadb_lifetime`, `struct task_token_data` |
| `com.apple.filesystems.apfs` | `0x20` | `pfkur_state_obj_t` | `ACMCredential`, `BufferOffsetParams`, `InputDMAConfiguration`, `PoolStatistics`, `T`, `j_purgeable_tombstone_t`, `pfkur_state_obj_t`, `struct icmp6_filter`, `struct sadb_lifetime`, `struct task_token_data` |
| `com.apple.iokit.IOSkywalkFamily` | `0x20` | `PoolStatistics` | `ACMCredential`, `BufferOffsetParams`, `InputDMAConfiguration`, `PoolStatistics`, `T`, `j_purgeable_tombstone_t`, `pfkur_state_obj_t`, `struct icmp6_filter`, `struct sadb_lifetime`, `struct task_token_data` |
| `com.apple.driver.ApplePearlSEPDriver` | `0x28` | `match_result` | `IOStatistics`, `j_extent_t`, `match_result`, `message_match_node_v1_t`, `snap_meta_ext_t`, `struct bwmeas`, `typeof(*pfioc_iface_un)` |
| `com.apple.driver.ApplePearlSEPDriver` | `0x28` | `message_match_node_v1_t` | `IOStatistics`, `j_extent_t`, `match_result`, `message_match_node_v1_t`, `snap_meta_ext_t`, `struct bwmeas`, `typeof(*pfioc_iface_un)` |
| `com.apple.filesystems.apfs` | `0x28` | `j_extent_t` | `IOStatistics`, `j_extent_t`, `match_result`, `message_match_node_v1_t`, `snap_meta_ext_t`, `struct bwmeas`, `typeof(*pfioc_iface_un)` |
| `com.apple.filesystems.apfs` | `0x28` | `snap_meta_ext_t` | `IOStatistics`, `j_extent_t`, `match_result`, `message_match_node_v1_t`, `snap_meta_ext_t`, `struct bwmeas`, `typeof(*pfioc_iface_un)` |
| `com.apple.filesystems.apfs` | `0x30` | `ier_telemetry_obj_t` | `ApplePPMCPMSSystemCapabilityFilter`, `QueueStatistics`, `T`, `ier_telemetry_obj_t` |
| `com.apple.iokit.IOSkywalkFamily` | `0x30` | `QueueStatistics` | `ApplePPMCPMSSystemCapabilityFilter`, `QueueStatistics`, `T`, `ier_telemetry_obj_t` |
| `com.apple.driver.AppleH16ANEInterface` | `0x34` | `SegmentInfo` | `H16ISPMultiCameraSessionStruct`, `SegmentInfo` |
| `com.apple.driver.AppleH16CameraInterface` | `0x34` | `H16ISPMultiCameraSessionStruct` | `H16ISPMultiCameraSessionStruct`, `SegmentInfo` |
| `com.apple.filesystems.apfs` | `0x38` | `j_file_extent_t` | `DisplayCapacityCurve`, `j_file_extent_t` |
| `com.apple.driver.AppleH16ANEInterface` | `0x40` | `ANEReqCallbackData` | `ANEReqCallbackData`, `IOSkywalkABFS`, `QueueStatistics`, `T` |
| `com.apple.iokit.IOSkywalkFamily` | `0x40` | `IOSkywalkABFS` | `ANEReqCallbackData`, `IOSkywalkABFS`, `QueueStatistics`, `T` |
| `com.apple.iokit.IOSkywalkFamily` | `0x40` | `QueueStatistics` | `ANEReqCallbackData`, `IOSkywalkABFS`, `QueueStatistics`, `T` |
| `com.apple.filesystems.apfs` | `0x42` | `ekwk_t` | `T`, `ekwk_t` |
| `com.apple.driver.AppleH16ANEInterface` | `0x48` | `RtRuntimePlanarMapOperationDescriptionPrivate` | `RtRuntimePlanarMapOperationDescriptionPrivate`, `struct kperf_usample_min`, `struct udpstat_local` |
| `com.apple.iokit.IOSkywalkFamily` | `0x50` | `QueueStatistics` | `QueueStatistics` |
| `com.apple.filesystems.apfs` | `0x58` | `aks_fv_blob_state_s` | `QueueStatistics`, `ack_history_entry_t`, `aks_fv_blob_state_s`, `lck_grp_t` |
| `com.apple.iokit.IOSkywalkFamily` | `0x58` | `QueueStatistics` | `QueueStatistics`, `ack_history_entry_t`, `aks_fv_blob_state_s`, `lck_grp_t` |
| `com.apple.iokit.IOGPUFamily` | `0x80` | `sIOGPUUserEvents` | `QueueStatistics`, `sIOGPUUserEvents`, `struct sIOGPUStartTimes`, `struct sockaddr_storage`, `typeof(**(&fc->socket.sockname))` |
| `com.apple.iokit.IOGPUFamily` | `0x80` | `struct sIOGPUStartTimes` | `QueueStatistics`, `sIOGPUUserEvents`, `struct sIOGPUStartTimes`, `struct sockaddr_storage`, `typeof(**(&fc->socket.sockname))` |
| `com.apple.iokit.IOSkywalkFamily` | `0x80` | `QueueStatistics` | `QueueStatistics`, `sIOGPUUserEvents`, `struct sIOGPUStartTimes`, `struct sockaddr_storage`, `typeof(**(&fc->socket.sockname))` |
| `com.apple.iokit.IOSurface` | `0x84` | `IOSurfaceColorAndSpatialKeysStruct` | `IOSurfaceColorAndSpatialKeysStruct` |
| `com.apple.driver.AppleSEPManager` | `0x88` | `T` | `T`, `spaceman_allocation_zone_info_phys_t` |
| `com.apple.filesystems.apfs` | `0x88` | `spaceman_allocation_zone_info_phys_t` | `T`, `spaceman_allocation_zone_info_phys_t` |
| `com.apple.filesystems.apfs` | `0x90` | `apfs_extended_purge_req_t` | `apfs_extended_purge_req_t`, `struct if_linkheuristics` |
| `com.apple.filesystems.apfs` | `0xb8` | `spaceman_statistics_t` | `spaceman_statistics_t` |
| `com.apple.iokit.IOSurface` | `0x150` | `IOSurfaceDescriptorPrivate` | `IOSurfaceDescriptorPrivate` |
| `com.apple.filesystems.apfs` | `0x170` | `ier_state_obj_t` | `ier_state_obj_t`, `lifs_setfsattr_context_t` |
| `com.apple.driver.AppleH16CameraInterface` | `0x248` | `ToFSACAnalytics` | `ToFSACAnalytics` |
| `com.apple.driver.AppleH16ANEInterface` | `0x268` | `sCSneCmdProcedureCallTriggerCacheRequest` | `sCSneCmdProcedureCallTriggerCacheRequest` |
| `com.apple.driver.ApplePearlSEPDriver` | `0x374` | `sequence_info_t` | `sequence_info_t` |
| `com.apple.filesystems.apfs` | `0x478` | `apfs_superblock_t` | `apfs_superblock_t` |
| `com.apple.filesystems.apfs` | `0x588` | `nx_superblock_t` | `nx_superblock_t` |
| `com.apple.driver.AppleH16ANEInterface` | `0x720` | `sCSneCmdInferenceCall` | `sCSneCmdInferenceCall` |
| `com.apple.driver.AppleH16ANEInterface` | `0x7f8` | `ANECircularBufferInfo` | `ANECircularBufferInfo` |
| `com.apple.driver.AppleH16ANEInterface` | `0xc60` | `sCSneCmdProcedureCall` | `sCSneCmdProcedureCall` |
| `com.apple.filesystems.apfs` | `0xc88` | `chunk_zone_info_cache_t` | `chunk_zone_info_cache_t` |
| `com.apple.driver.AppleH16ANEInterface` | `0x18a8` | `sCSneCmdProcedureCallWithCustomBarsFix` | `sCSneCmdProcedureCallWithCustomBarsFix` |
| `com.apple.driver.AppleH16ANEInterface` | `0x1a30` | `sCSneCmdProcedureCallWithSignalEvents` | `sCSneCmdProcedureCallWithSignalEvents` |
| `com.apple.driver.AppleM2ScalerCSCDriver` | `0x2010` | `toneMapLUT_t` | `toneMapLUT_t` |
| `com.apple.driver.AppleH16ANEInterface` | `0x37f8` | `sCSneCmdInferenceCallProperty` | `sCSneCmdInferenceCallProperty` |
| `com.apple.driver.ApplePearlSEPDriver` | `0x7818` | `dma_data_pages_t` | `dma_data_pages_t` |
| `com.apple.driver.AppleSEPManager` | `0x9000` | `struct gl_record` | `struct gl_record` |

Because the whole data heap is per-size shared (§3b), the far larger co-tenant set is *every* `kalloc_data` allocation of the same size class — including plain kernel data the app can grow or free. The per-size groups above are only the *typed* data-only members.

## 5. Exploit limit — dataset, not a primitive [H]

Two conditions would turn the map into a primitive; neither is confirmed on `24A446`:
1. a `KT_DATA_ONLY` object is freed while a **typed** object still holds a pointer to it, and that **typed** object later dereferences a field through the stale pointer. (The victim's own bytes are attacker-chosen after reclaim; the dereference site must be in a *different*, pointer-bearing object, because data-only objects carry no pointers of their own.) The reclaim is now easy (§3b, generic spray) — the missing half is the free-without-invalidate.
2. an OOB **write** whose destination lands in the data heap, rewriting a co-tenant.

Status against the live candidates:
- AppleKeyStore CVE-2026-84593 (#21): instance is generic `kalloc.512`; consumed `+0x170` pair is PAC-guarded (`0xcda1`) → reclaim panics.
- IOSurface notify UAF: victim (`site.IOSurfaceNotifyRequest`) is pointer-bearing → data-heap spray cannot reach it (the IOSurface kext has **zero** data-only views — confirmed here).
- HID caps-table OOB **read** (#20): present on target; descriptor is provider-origin (`slot+0x5a0`), hardware/entitlement-gated → no uid-501 delivery.
- ANE `processInputBufferMappingInfo` OOB write (#62): container is the variable-size view `site.ANECoalesceInfo` (`0x8c24490`: `kalloc_type_impl(view=0xfffffff0080011a0, size=count*0xc00)` via PAC stub `0x8d657d0`→`0xfffffff008009720`). Overflow is pool-relative; the success-path cleanup walk panics at `count=0x100` → deterministic DoS.
**Next concrete audit (condition 1):** for the app-reachable data-only types a *typed* container points to — `site.sCSneCmd*` (ANE, app-supplied content, `0x720`/`0xc60`/`0x18a8`/`0x1a30`/`0x37f8`), `site.sIOGPUUserEvents` (`0x80`, IOGPU), `site.toneMapLUT_t` (`0x2010`, M2Scaler) — locate a free that leaves the container pointer live. That is the free-without-invalidate search.

## 6. Alloc callsites of the candidate data-only types [O]

Whole-`__text` `adrp`+`add` scan (301 sections). Note the ADRP immediate must be parsed after stripping the `#`; a naive `int(op_str.split(',')[1], 16)` silently skips every site and yields a false zero. Each candidate has exactly one reference — a single alloc callsite — in its own kext:

| type | view VA | alloc callsite | alloc trampoline |
| --- | --- | --- | --- |
| `site.sCSneCmdInferenceCall` (`0x720`) | `0xfffffff007ffaa30` | `0xfffffff008c549f0` (ANE) | stub `0x8d657c0` → ptbl `0xfffffff008009718` |
| `site.sCSneCmdProcedureCall` (`0xc60`) | `0xfffffff007ffa770` | `0xfffffff008c4672c` (ANE) | — |
| `site.sIOGPUUserEvents` (`0x80`) | `0xfffffff0082a1478` | `0xfffffff00a055ec4` (IOGPU) | `bl 0xa0875e0` |
| `site.toneMapLUT_t` (`0x2010`) | `0xfffffff0080ad7e8` | `0xfffffff0091295b4` (M2Scaler) | `bl 0x9192aa8` |
| `site.IOSurfaceRootUserClient` (`0x148`, control) | `0xfffffff008327258` | `0xfffffff00a371a2c` (IOSurface) | `bl 0xa3829ec` |

The `sCSneCmdInferenceCall` alloc (`0x8c549f0`) builds the command object and stores fields at `+0x1c`, then continues into the ANE submission path; locating the matching free/refcount of the same object is the next artifact.


## 7. Condition-1 audit: free-without-invalidate search [O, partial negative]

Goal: for the app-reachable data-only types a typed container points to, find a free that leaves the container's pointer live (the primitive half that §3b's reclaim half needs).

**7a. Correction to §6.** The single type-view reference is either the *alloc* or the *free*, not always the alloc. Measured at each site:

| type | view VA | site VA | kind | evidence |
| --- | --- | --- | --- | --- |
| `site.sCSneCmdInferenceCall` (`0x720`) | `0x7ffaa30` | `0x8c549f0` | **alloc** | `x0=view; bl 0x8d657c0` → ptbl `0x718` → wrapper `0xb2d0948` (`ldr w8,[x0,#0x28]; tst #0x10; …; b kalloc_type_impl`) |
| `site.sCSneCmdProcedureCall` (`0xc60`) | `0x7ffa770` | `0x8c4672c` | view-select | `adrp x10,#0x7ffa000; add x10,#0x770; tst w8,#2; csel x0,x10,x9,eq` (x9 = `0x7ffa730` `…CustomBarsFix`) — picks between the two views; the `bl` follows |
| `site.sIOGPUUserEvents` (`0x80`) | `0x82a1478` | `0xa055ec4` | **free** | `x1=[x19,#0x58]; str xzr,[x19,#0x58]; x0=view; bl 0xa0875e0` → ptbl `0x82a3080` → wrapper `0xb2d0b44` → `kfree_type_impl` |
| `site.toneMapLUT_t` (`0x2010`) | `0x80ad7e8` | `0x91295b4` | alloc/free | `bl 0x9192aa8` |

**7b. `kfree_type_impl` heap routing — measured on target [O].** The free wrapper `0xb2d0b44` tail-calls `0xabe8414`:
```
ldr  x8, [x0]            ; zv_zone; if non-null -> 0xac5f980 (zoned free)
ldp  w10, w9, [x0,#0x28] ; w10=kt_flags, w9=kt_size
tst  w10, #0x8000        ; (var/processed selector)
csel x8, x11, x8, eq
tst  w10, #8             ; KT_DATA_ONLY
adrp x12, 0x7e83000 ; add x12, x12, #0x530
csel x0, x8, x12, eq     ; DATA_ONLY -> data heap 0x7e83030
and  x2, x9, #0xffffff   ; size
b    kfree-to-heap
```
This is the free-side twin of `kalloc_type_get_heap()` (§3b): a data-only object is released to the **data heap**, exactly where a plain `kfree_data`/`kfree_type` data allocation lives. **Reclaim pairing confirmed in the target binary**, not only in source.

**7c. Free discipline observed.** The one data-only free site (`sIOGPUUserEvents`, `0xa055eb8`) does `ldr x1,[x19,#0x58]` → `cbz` → `str xzr,[x19,#0x58]` → `kfree_type(view,x1)` → `str xzr,(again)`. The container field `+0x58` is **zeroed before the free** — invalidate-then-free. The ANE var-path teardown loop (`0x8d48270`) likewise `str xzr`s each parallel-array slot around its `kfree_type` calls. No stale container pointer is left in these fields.

**7d. ANE `sCSneCmdInferenceCall` free path.** The fixed view `0x7ffaa30` is referenced exactly once in the whole image (the alloc). The free therefore does **not** reload the fixed view; it releases via the generic/var data path, consistent with §7b. There is no view-reload free site, so no free-without-invalidate is visible from the type-view references.

**7e. Verdict.** For the three candidate types, the **reclaim** half (§3b/§7b) is confirmed and cheap, but the **free-without-invalidate** half is **not present** at the level observable from view references: the sole data-only free zeroes its container slot first, and the other types release without leaving a reloadable view. Condition 1 is **unmet** for these objects. A primitive is not obtained; the reclaim geometry alone is not sufficient. Remaining avenue: operator-authorized destructive trigger (see `root16e/leads.md` row 23).

