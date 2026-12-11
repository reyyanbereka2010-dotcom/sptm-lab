<!--
[INPUT]: depends on the two iPhone17,5 fileset kernelcaches
         23E254 (target, lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5)
         and 23F77 (26.5, lab/kc/26.5/23F77__iPhone17,5/kernelcache.release.iPhone17,5),
         the KDK name chains (namechain/names_chain.json for 23E254,
         names_23F77.json for 23F77, funcs_{23E254,23F77}.json for extents),
         capstone 5.0.7 ARM64 disassembly, `lab/kc/kext_func_diff.py` regions,
         and the KDK-27.0 xnu source (osfmk/kern/syscall_sw.c trap names,
         osfmk/ipc/mach_msg.c, osfmk/kern/ipc_mig.c).
[OUTPUT]: the complete 128-slot mach_trap_table on 23E254 (62 live handlers,
          66 kern_invalid filler slots), every live handler's copyin/copyout
          sink with its exact length and bound instruction, an explicit
          negative list (no trap dereferences a caller address and no trap
          hands back a raw kernel VA), and the 23E254->23F77 handler/MIG
          service-routine delta (5 handler bodies, all recompile churn or
          helper inlining; 1 MIG routine, no logic change).
[POS]: wave-1 write-up for root16e. It is a host-only static audit of the
       Mach-trap and MIG-routine surface; it claims no primitive and runs no
       device command. It closes the "did 23F77 add validation to a
       mach-trap/MIG handler" question with a negative.
-->

# Wave-1 Mach/MIG trap surface — iPhone 16e / 23E254 (2026-12-04)

Target: iPhone 16e `iPhone17,5`, `t8140`, iOS `26.4.1`, build `23E254`.
Diff side: iOS 26.5 `23F77__iPhone17,5`. Same device model, same XNU branch.
Host-only: no device command ran for this document.

Standing verdict unchanged: `kread backend: NONE`, `kwrite backend: NONE`.

## 0. Result in one line

The 128-slot `mach_trap_table` was enumerated on `23E254`: **62 live handlers**,
66 slots point at the `kern_invalid` filler. Every live handler that moves data
across the privilege boundary does so **only** through the shared
`_copyin` (`0xfffffff00a832444`) / `_copyout` (`0xfffffff00a832ef4`) helpers, at
a **fixed small length** or a **bounded count**; no handler dereferences a
caller-supplied address in the kernel, and no handler returns a raw kernel
pointer. The whole `23E254`→`23F77` delta on this surface is recompile churn
(struct-offset shifts, relocations) plus inlining of `task->bsd_info` access;
**no handler or MIG service routine gains a security-relevant bound**.

## 1. Table location and method `[O]`

`mach_trap_t` is 24 bytes in these builds (xnu-121.6 `osfmk/kern/syscall_sw.h`):

| offset | field |
|---|---|
| `+0x00` | `mach_trap_arg_count` `u8`, `mach_trap_u32_words` `u8`, `mach_trap_returns_port` `u8`, pad `u8` |
| `+0x08` | `mach_trap_function` (chained-fixup pointer) |
| `+0x10` | `mach_trap_arg_munge32` (chained-fixup pointer; 0 for `kern_invalid`) |

Decode: `VA = 0xfffffff007004000 + (w & 0xffffffff)`.

| build | table file offset | table VA | first slot VA |
|---|---|---|---|
| `23E254` | `0xca8000` | `0xfffffff007cac000` | `0xfffffff007cac000` |
| `23F77`  | `0xcac018` | `0xfffffff007cb0018` | `0xfffffff007cb0018` |

Slot `+0x08` was read for all 128 slots on both builds; the packed
`arg_count`/`u32_words` bytes were read from `+0x00` and cross-checked against
the KDK-27.0 `MACH_TRAP(...)` list in `syscall_sw.c` (e.g. slot 10 → arg count
`4`, u32 words `5`; slot 47 → arg count `8`, u32 words `16`). All 62 names align
with the xnu source order. The name chain does not name the `kern_invalid`
filler (it mislabels the shared filler at `0xfffffff00a7114e4` as
`thread_set_x86_64_compat_trap`); the filler is identified **structurally** —
the 66 non-live slots all point at one address
(`0xfffffff00a7114e4`) whose body returns `KERN_INVALID_ARGUMENT`
(`mov w0,#4; ret`), with a `_DebuggerWithContext` call gated by a global flag
at `[0xfffffff00b1e1000+0x3a8]`.

Helper scripts (host, `python3` + capstone 5.0.7):
`/private/var/.../opencode/{machlib.py,w1_enum.py,w1_tab.py,w1_calls.py,w1_sinks.py,w1_hdiff.py,w1_canondiff.py,w1_mig.py,w1_migdiff.py}`.

## 2. Full trap enumeration (62 live slots)

Slots not listed (`0-9`, `17`, `30`, `54-57`, `64-69`, `71`, `73-75`, `78-87`,
`97-99`) hold the `kern_invalid` filler. Byte-for-byte, the live/filler pattern
is **identical** on `23F77`; no trap was added or removed.

| # | trap | `23E254` handler | `23F77` handler |
|---|---|---|---|
| 10 | mach_vm_allocate_trap | `0xfffffff00a68dfec` | `0xfffffff00a6963d8` |
| 11 | mach_vm_purgable_control_trap | `0xfffffff00a68e290` | `0xfffffff00a69667c` |
| 12 | mach_vm_deallocate_trap | `0xfffffff00a68e0a4` | `0xfffffff00a696490` |
| 13 | task_dyld_process_info_notify_get_trap | `0xfffffff00a68f19c` | `0xfffffff00a697588` |
| 14 | mach_vm_protect_trap | `0xfffffff00a68e110` | `0xfffffff00a6964fc` |
| 15 | mach_vm_map_trap | `0xfffffff00a68e19c` | `0xfffffff00a696588` |
| 16 | mach_port_allocate_trap | `0xfffffff00a68e35c` | `0xfffffff00a696748` |
| 18 | mach_port_deallocate_trap | `0xfffffff00a68e3fc` | `0xfffffff00a6967e8` |
| 19 | mach_port_mod_refs_trap | `0xfffffff00a68e468` | `0xfffffff00a696854` |
| 20 | mach_port_move_member_trap | `0xfffffff00a68e4dc` | `0xfffffff00a6968c8` |
| 21 | mach_port_insert_right_trap | `0xfffffff00a68e54c` | `0xfffffff00a696938` |
| 22 | mach_port_insert_member_trap | `0xfffffff00a68e864` | `0xfffffff00a696c50` |
| 23 | mach_port_extract_member_trap | `0xfffffff00a68e8d4` | `0xfffffff00a696cc0` |
| 24 | mach_port_construct_trap | `0xfffffff00a68e944` | `0xfffffff00a696d30` |
| 25 | mach_port_destruct_trap | `0xfffffff00a68ea04` | `0xfffffff00a696df0` |
| 26 | mach_reply_port_trap | `0xfffffff00a6d2148` | `0xfffffff00a6da89c` |
| 27 | thread_self_trap | `0xfffffff00a6d2014` | `0xfffffff00a6da768` |
| 28 | task_self_trap | `0xfffffff00a6d1ee0` | `0xfffffff00a6da634` |
| 29 | host_self_trap | `0xfffffff00a6cca58` | `0xfffffff00a6d51ac` |
| 31 | mach_msg_trap | `0xfffffff00a68fc7c` | `0xfffffff00a698068` |
| 32 | mach_msg_overwrite_trap | `0xfffffff00a68fc70` | `0xfffffff00a69805c` |
| 33 | semaphore_signal_trap | `0xfffffff00a70f588` | `0xfffffff00a7184e0` |
| 34 | semaphore_signal_all_trap | `0xfffffff00a70f6d8` | `0xfffffff00a718630` |
| 35 | semaphore_signal_thread_trap | `0xfffffff00a70f2f0` | `0xfffffff00a718248` |
| 36 | semaphore_wait_trap | `0xfffffff00a70fb1c` | `0xfffffff00a718a74` |
| 37 | semaphore_wait_signal_trap | `0xfffffff00a70fe4c` | `0xfffffff00a718da4` |
| 38 | semaphore_timedwait_trap | `0xfffffff00a70fcf4` | `0xfffffff00a718c4c` |
| 39 | semaphore_timedwait_signal_trap | `0xfffffff00a70ff60` | `0xfffffff00a718eb8` |
| 40 | mach_port_get_attributes_trap | `0xfffffff00a68e6f8` | `0xfffffff00a696ae4` |
| 41 | mach_port_guard_trap | `0xfffffff00a68ea78` | `0xfffffff00a696e64` |
| 42 | mach_port_unguard_trap | `0xfffffff00a68eaec` | `0xfffffff00a696ed8` |
| 43 | mach_generate_activity_id_trap | `0xfffffff00a68d2e0` | `0xfffffff00a6956ac` |
| 44 | task_name_for_pid | `0xfffffff00abb7720` | `0xfffffff00abc1b90` |
| 45 | task_for_pid_trap | `0xfffffff00abb71ac` | `0xfffffff00abc161c` |
| 46 | pid_for_task_trap | `0xfffffff00abb7060` | `0xfffffff00abc14c0` |
| 47 | mach_msg2_trap | `0xfffffff00a68fc8c` | `0xfffffff00a698078` |
| 48 | macx_swapon_trap | `0xfffffff00ac63f94` | `0xfffffff00ac6e6a4` |
| 49 | macx_swapoff_trap | `0xfffffff00ac63fa0` | `0xfffffff00ac6e6b0` |
| 50 | thread_get_special_reply_port_trap | `0xfffffff00a6d21dc` | `0xfffffff00a6da930` |
| 51 | macx_triggers_trap | `0xfffffff00ac63f1c` | `0xfffffff00ac6e62c` |
| 52 | macx_backing_store_suspend_trap | `0xfffffff00ac63f10` | `0xfffffff00ac6e620` |
| 53 | macx_backing_store_recovery_trap | `0xfffffff00ac63f04` | `0xfffffff00ac6e614` |
| 58 | pfz_exit_trap | `0xfffffff00a710468` | `0xfffffff00a7193e8` |
| 59 | swtch_pri_trap | `0xfffffff00a710598` | `0xfffffff00a719518` |
| 60 | swtch_trap | `0xfffffff00a710474` | `0xfffffff00a7193f4` |
| 61 | thread_switch_trap | `0xfffffff00a71094c` | `0xfffffff00a7198cc` |
| 62 | clock_sleep_trap | `0xfffffff00a6989b8` | `0xfffffff00a6a0dd0` |
| 63 | mach_vm_reclaim_update_kernel_accounting_trap | `0xfffffff00a68f72c` | `0xfffffff00a697b18` |
| 70 | host_create_mach_voucher_trap | `0xfffffff00a68edb8` | `0xfffffff00a6971a4` |
| 72 | mach_voucher_extract_attr_recipe_trap | `0xfffffff00a68efb4` | `0xfffffff00a6973a0` |
| 76 | mach_port_type_trap | `0xfffffff00a68eb5c` | `0xfffffff00a696f48` |
| 77 | mach_port_request_notification_trap | `0xfffffff00a68ebf0` | `0xfffffff00a696fdc` |
| 88 | `_exclaves_ctl_trap` | `0xfffffff00a6a183c` | `0xfffffff00a6a9c74` |
| 89 | mach_timebase_info_trap | `0xfffffff00a69619c` | `0xfffffff00a69e5b4` |
| 90 | mach_wait_until_trap | `0xfffffff00a6978e4` | `0xfffffff00a69fcfc` |
| 91 | mk_timer_create_trap | `0xfffffff00a6e8a0c` | `0xfffffff00a6f11cc` |
| 92 | mk_timer_destroy_trap | `0xfffffff00a6e8ef0` | `0xfffffff00a6f16b0` |
| 93 | mk_timer_arm_trap | `0xfffffff00a6e8fb4` | `0xfffffff00a6f1774` |
| 94 | mk_timer_cancel_trap | `0xfffffff00a6e91f4` | `0xfffffff00a6f19b4` |
| 95 | mk_timer_arm_leeway_trap | `0xfffffff00a6e91dc` | `0xfffffff00a6f199c` |
| 96 | debug_control_port_for_pid | `0xfffffff00abb8680` | `0xfffffff00abc2af0` |
| 100 | iokit_user_client_trap | `0xfffffff00ae2de44` | `0xfffffff00ae3829c` |

Slot 44/88/96 are unnamed in the chain; the names above are taken from the
xnu-121.6 `syscall_sw.c` table (`/* 44 */ "task_name_for_pid"`, etc.).

Slot 31/32 (`mach_msg_trap`, `mach_msg_overwrite_trap`) resolve to 3-instruction
stubs (`mov w0,#0x2e; ret`, with slot 31 also `str xzr,[x0,#0x38]`). They carry
no user copy; on this build the legacy message traps are serviced by the trap
dispatcher's munger path, while the table body for message I/O is slot 47
`mach_msg2_trap` (see §3, §5).

## 3. copyin / copyout sink table (live handlers with user traffic)

Shared sinks on `23E254`: `_copyin` `0xfffffff00a832444`, `_copyout`
`0xfffffff00a832ef4`. Every length below is either a fixed `mov w2,#N` or a
count guarded by a compare in the same block.

| # | handler | sink(s) | length | bound instruction `[O]` |
|---|---|---|---|---|
| 10 | mach_vm_allocate_trap | copyin → stack, copyout → user | 8, 8 | `mov w2,#8` (both); dest/source pointer `[x19,#8]` |
| 11 | mach_vm_purgable_control_trap | copyin, copyout | 4, 4 | `mov w2,#4` |
| 13 | task_dyld_process_info_notify_get_trap | copyin; copyout; copyout | 4; 4; `count*4` | `mov w2,#4`; `add x0,sp,#0x50; ldr x1,[x23,#8]; mov w2,#4`; `lsl x2,x9,#2` guarded by `cmp w9,#9; b.hs` (≤8 entries) |
| 15 | mach_vm_map_trap | copyin, copyout | 8, 8 | `mov w2,#8` |
| 16 | mach_port_allocate_trap | copyout | 4 | `mov w2,#4` |
| 24 | mach_port_construct_trap | copyin, copyout | 0x18, 4 | `mov w2,#0x18` / `mov w2,#4` |
| 40 | mach_port_get_attributes_trap | copyin; copyout; copyout | 4; 4; `count*4` | `mov w2,#4`; `lsl x2,x8,#2` guarded by `cmp w8,#0x12; b.hs` (≤0x11); count itself pre-checked per flavor (`cmp w9,#0xa` / `#0x11`) |
| 43 | mach_generate_activity_id_trap | copyout | 8 | `mov w2,#8`; source `ldadd x8,x8,[global counter]` |
| 45 | task_for_pid_trap | copyout (port name) | 4 | `mov w2,#4`; path gated by `_task_for_pid_posix_check` |
| 46 | pid_for_task_trap | copyout (pid) | 4 | `mov w2,#4` |
| 47 | mach_msg2_trap | copyin (message + descriptors) | `24 * n`, `n<=2` | `add w8,w28,w28,lsl#1; lsl w2,w8,#3` guarded by `cmp w28,#2; b.hi` and `cbz w28` → 24 or 48 bytes |
| 62 | clock_sleep_trap | copyout | 8 | `mov w2,#8` |
| 63 | mach_vm_reclaim_update_kernel_accounting_trap | copyout, copyout | 8, 8 | `mov w2,#8` |
| 70 | host_create_mach_voucher_trap | copyin (recipe); copyout (port name) | `len`; 4 | copyin length `sxtw x2,w1`, `w1=[x19,#0x10]`, guarded by `tbnz w1,#0x1f` (reject sign) and `cmp w1,#0x1400; b.ls`; copyout `mov w2,#4` |
| 72 | mach_voucher_extract_attr_recipe_trap | copyin; copyin; copyout; copyout | 4; `len`; `count`; 4 | `len=[sp,#0xc]` guarded by `cmp w8,#0x1400; b.ls`; alloc/stack choice by `cmp w20,#0x101`; copyout length `w2=[sp,#0xc]` = kernel-produced count ≤ validated `len`; final `mov w2,#4` |
| 76 | mach_port_type_trap | copyout | 4 | `mov w2,#4` |
| 77 | mach_port_request_notification_trap | ipc_object_copyin; copyout; ipc_object_copyout | 4; port name | `mov w2,#4`; copyin is `_ipc_object_copyin` (port-right, not a raw address) |
| 89 | mach_timebase_info_trap | copyout | 8 | `mov w2,#8`; source = global `timebase` numer/denom |
| 94 | mk_timer_cancel_trap | copyout | 8 | `mov w2,#8` |

Handlers with **no** user copy (port/thread/task state only): 12, 14, 18-23, 25,
26-29, 33-39, 41, 42, 48-53, 58-61, 90, 91, 92, 93, 95, 100.

## 4. Pointer-disclosure check — none

Every value the traps write back to userspace is an **index, integer attribute,
or constant**, never a raw kernel VA:

- 45 `task_for_pid`, 70 `host_create_mach_voucher`, 13, 77 return a **Mach port
  name** (a small namespaced integer), produced by `_ipc_object_copyout` /
  `_convert_*_to_port`.
- 40 `mach_port_get_attributes` returns integer port attributes. The body
  (`_mach_port_get_attributes`, `0xfffffff00a691dac`) computes them from
  `_ipc_port_translate_receive` state with bitfield ops and
  `_mach_port_get_status_helper`; no pointer store. The `count` array is bounded
  by `cmp w8,#0x12` and per-flavor `cmp w9,#0xa` / `cmp w9,#0x11`.
- 89 `mach_timebase_info` returns two `u32` numer/denom constants.
- 43 `mach_generate_activity_id` returns a `u64` counter.
- 46 `pid_for_task` returns a `pid` (read through `task->bsd_info+...`).

No handler returns a kernel text/data pointer, a `kobject` address, or a
`vm_map`/`vm_object` pointer.

## 5. `23E254` → `23F77` delta on this surface

### 5.1 Mach-trap handler bodies

Canonicalised (addresses folded) instruction-multiset diff over all 62 handlers:
**5 differ**, and all 5 are churn:

| # | handler | A ins | B ins | nature of delta `[O]` |
|---|---|---|---|---|
| 44 | task_name_for_pid | 291 | 291 | global-struct offset shifts (`+0x7ac`→`+0x7b4`, `+0xc58`→`+0xc68`, `+0x200`→`+0x258`) and one callee re-symbolised to `_get_bsdtask_info`; 1:1 |
| 46 | pid_for_task_trap | 83 | 87 | a helper `bl` inlined to PAC-authenticated `ldr x16,[x20+0x318]; cbz; autda; ldr w8,[x16+0x18]`; same pid field; offset shifts |
| 47 | mach_msg2_trap | 432 | 433 | register-allocation reshuffle + a stack-slot rebalance (`stp q0,q0,[x19+0x380]` → `ldr x19,[sp+0x48]; add x8,x19,#k; stp q0,q0,[x8]`); **no new compare/branch** |
| 88 | `_exclaves_ctl_trap` | 1098 | 1110 | frame grew 0x10, stacked-register reshuffle, `_get_bsdtask_info` inlined; offset shifts; **no new guard** |
| 96 | debug_control_port_for_pid | 284 | 284 | offset shifts + callee re-symbolisation; 1:1 |

Trap 46 example — A (23E254) calls the bsd_info helper; B (23F77) inlines the
same PAC-authenticated `task+0x318` deref:

```text
A  ... mov x0,x20; bl _get_bsdtask_info; mov w0,#... ; str w0,[sp,#0xc]
B  ... ldr x16,[x20,#0x318]; cbz x16,<slow>; add x17,x20,#k; movk x17,#..,lsl#48
       autda x16,x17; ldr w8,[x16,#0x18]; str w8,[sp,#0xc]
```

This is compiler inlining of `task->bsd_info->pid`, not a new validation.

### 5.2 MIG service-routine tables

Seven server-routine tables were parsed from the stub bodies
(`mach_vm_server_routine` `0xfffffff00a75cda0`, `task_*` `0xfffffff00a767e38`,
`mach_port_*` `0xfffffff00a75b118`, `mach_host_*` `0xfffffff00a758ab0`,
`thread_act_*` `0xfffffff00a76a028`, `clock_*` `0xfffffff00a753ea4`,
`memory_entry_*` `0xfffffff00a75d674`). Every routine present in both builds was
body-diffed. **Exactly one** differs:

- `_Xtask_terminate` (task id `0xd4a`): 50 instructions both sides; the only
  differences are two `bl` targets resolving to `_get_bsdtask_info` and
  `_task_terminate_internal` in the name chain on `23F77`. No logic change.

A callee-level pass over 149 distinct named callees of the app-reachable MIG
wrappers listed 18 with a folded-body ratio `< 0.999`; spot checks
(`_vm_deferred_reclamation_buffer_allocate_internal` r=0.750,
`_mach_port_kobject_description_from_user` r=0.947, `_task_set_exception_ports`
r=0.921, `_thread_policy_get` r=0.865) show the same two causes as §5.1 —
struct offset shifts and inlining of `_get_bsdtask_info` / PAC-authenticated
`task+0x318` loads — plus relocation. No callee inserts a new compare/branch
before a store of caller-influenced data.

## 6. Cross-check against `results/`

- `results/mig_syscall_recheck_2026-11-10.md` (A15 / `24A446`→`24B119`): the
  controlling result there is identical — *zero inserted attacker-indexed
  stores in the app-reachable changed surface*. This document confirms the
  conclusion holds for the `23E254`→`23F77` pair and enumerates the trap table
  explicitly rather than sampling.
- `results/kernel_ipc_table_walk_guard_recheck_2026-11-10.md`: traces the
  `24A446` path from **Mach trap 13** (`task_dyld_process_info_notify_get_trap`)
  into an IPC-table walk helper and finds the later guard is a fail-stop
  (`brk #0xbffc`), not a recoverable disclosure. Consistent with §3 row 13:
  the trap's own copies are fixed/bounded.
- `results/kernel_ipc_copyout_bounds_recheck_2026-11-10.md`: the paired IPC
  table-bound fix is a `count*0x18+0x18` overflow check, no primitive.
- `results/g5_copyout_mem_origin_triage_2026-11-23.md`: the 89 `x0=mem`
  `copyout` source-origin rows are closed clean negatives. The Mach-trap
  `copyout` sites here are the fixed-length/fixed-stack subset and are trivially
  inside that closure.
- `root16e/leads.md`: standing verdict `kread backend: NONE`,
  `kwrite backend: NONE`. This document adds no row that changes it.

No candidate from this surface duplicates a `results/` closure.

## 7. Negative list — bound instruction for each user-traffic trap

Strongest address-selectable candidate: **none**. The narrowest entry point is
trap 70 `host_create_mach_voucher_trap`, whose `copyin` length is a caller `u32`
(`[x19,#0x10]`, argument "recipe size"), but the length is clamped
(`cmp w1,#0x1400; b.ls`, plus a sign reject `tbnz w1,#0x1f`), the destination is
a kernel stack buffer or a fresh `kalloc(len)`, and the source is a userspace
address validated by `_copyin`. It selects no kernel address and its return
value is a port name.

| # | trap | what the bound is | why it is not address-selectable |
|---|---|---|---|
| 10 | mach_vm_allocate | `mov w2,#8` in, `mov w2,#8` out | fixed 8-byte address in/out through `copyin`/`copyout` |
| 11 | mach_vm_purgable_control | `mov w2,#4` | fixed |
| 13 | task_dyld_...notify_get | `mov w2,#4`; `lsl x2,x9,#2` with `cmp w9,#9;b.hs` | copyout count ≤ 8; port-name copyout |
| 15 | mach_vm_map | `mov w2,#8` | fixed |
| 16 | mach_port_allocate | `mov w2,#4` | fixed |
| 24 | mach_port_construct | `mov w2,#0x18` in, `mov w2,#4` out | fixed |
| 40 | mach_port_get_attributes | `lsl x2,x8,#2` with `cmp w8,#0x12;b.hs`; flavor `cmp w9,#0xa`/`#0x11` | count bounded; values are integers |
| 43 | mach_generate_activity_id | `mov w2,#8` | fixed counter |
| 45 | task_for_pid | `mov w2,#4` | fixed port name; posix/entitlement gate |
| 46 | pid_for_task | `mov w2,#4` | fixed pid |
| 47 | mach_msg2 | `lsl w2,w8,#3` with `cmp w28,#2;b.hi` | descriptor count ≤ 2, 24/48 B |
| 62 | clock_sleep | `mov w2,#8` | fixed |
| 63 | mach_vm_reclaim_update_kernel_accounting | `mov w2,#8` | fixed |
| 70 | host_create_mach_voucher | `sxtw x2,w1` with `cmp w1,#0x1400;b.ls` + `tbnz w1,#0x1f`; copyout `mov w2,#4` | length clamped ≤ 0x1400; dest = stack/kalloc; port name out |
| 72 | mach_voucher_extract_attr_recipe | `cmp w8,#0x1400;b.ls`; copyout `w2=[sp,#0xc]` ≤ valid size; `mov w2,#4` | length clamped; count is kernel-produced |
| 76 | mach_port_type | `mov w2,#4` | fixed |
| 77 | mach_port_request_notification | `mov w2,#4` + `_ipc_object_copyin`/`copyout` | fixed; port-right copies |
| 89 | mach_timebase_info | `mov w2,#8` | fixed constants |
| 94 | mk_timer_cancel | `mov w2,#8` | fixed |

## 8. What was established and what was not

Established `[O]`: the table location and full 128-slot decode on both builds;
the live-handler set; the copyin/copyout length and its bound for every
user-traffic handler; the 5-handler / 1-routine `23E254`→`23F77` delta and its
churn/inlining classification.

Not established: per-trap **reachability without entitlements** for the
task-directed traps (13, 44, 45, 46, 88, 96) was reasoned from the calls' gates
(`_task_for_pid_posix_check`, `task_dyld` notifier state) in the handler bodies,
not exercised on device. The MIG callee pass covers the 149 callees resolvable
in the name chain; unnamed callees of the wrappers are outside its coverage.
Neither affects the negative: the user-copy sinks and their bounds are observed
directly in the handler bodies.

Host-only; no primitive claimed.

