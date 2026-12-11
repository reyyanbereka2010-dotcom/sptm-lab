<!--
[INPUT]: depends on the two iPhone17,5 fileset kernelcaches
         23E254 (target, iOS 26.4.1) and the later-build filesets
         23F77 (26.5), 23G83 (26.6.1), 24A446 (27.0.1), 24B156 (27.2.1);
         on the AppleH16ANEInterface / AppleT8140ANEHAL kexts inside
         those images (kext_sections/get_section/decode_funcstarts from
         lab/kc/kext_func_diff.py + lab/kc/funcstarts.py); on the KDK-27
         name chain (.../opencode/namechain/{names_chain,names_23F77,
         funcs_23E254,funcs_23F77}.json); and on the advisory source text
         results/adv/ios27.txt and results/adv/ios265.txt.
[OUTPUT]: localizes two 2026 race CVEs to the build and (where possible)
           to the exact instruction: the Apple Neural Engine race
           CVE-2026-84634 (H16 kext, `_gated`->`_locked` conversion plus
           the caller-indexed mapping-info store) and the XNU kernel race
           CVE-2026-28986 (component pinned, fixed function not pinned,
           with the app-reachability and UAF reasoning). It corrects the
           task's CVE labelling against the published advisories.
[POS]: per-lead evidence for root16e lead 19 (app-openable user-client
        input->memory surface; AppleH16ANEInterface) and a new lead for
        the 26.5 kernel race. It is a static localization only and claims
        no kernel read or write primitive.
-->

# Wave-1 race CVEs — ANE race (84634) and kernel race (28986) (2026-12-04)

Target: iPhone 16e `iPhone17,5`, `t8140`, iOS `26.4.1`, `23E254`.
Comparisons: `23E254` → `24A446` (iOS 27.0.1, asked) and `23E254` →
`24B156` (iOS 27.2.1), plus `23E254` → `23F77` (iOS 26.5) for the core
kernel. All sides are `iPhone17,5` (same-model diffs only).
Host-only: no device command was run for this document.
Standing verdict unchanged: `kread backend: NONE`, `kwrite backend: NONE`.

## 0. Result in one line

`[O]` The Apple Neural Engine "race → write kernel memory" is **CVE-2026-84634**
on the H16 kext `com.apple.driver.AppleH16ANEInterface`; the fix is the
`_gated`→`_locked` concurrency conversion present in `24A446` and absent in
`23E254`, and the caller-indexed store it protects is `str w22,[x12]` in
`processInputBufferMappingInfo`. `[O]` **CVE-2026-28986** is an XNU core-kernel
race fixed in `26.5`/`23F77`; its component is pinned to `com.apple.kernel` but
its fixed function is **not** pinned in this pass (candidate matrix in §5).

## 1. CVE labelling — corrected against the advisories `[O]`

The task background mislabelled the ANE CVEs. The published text
(`results/adv/ios27.txt` lines 85-102, "Apple Neural Engine" block):

| CVE | Apple impact wording | Apple description | real class |
|---|---|---|---|
| `CVE-2026-65408` | "unexpected system termination" | integer overflow, improved input validation | ANE **integer overflow** (DoS) |
| `CVE-2026-84634` | "unexpected system termination **or write kernel memory**" | race condition, additional validation | ANE **race** ⟵ the write-kernel-memory one |
| `CVE-2026-84595` | "unexpected system termination" | out-of-bounds write, improved bounds checking | ANE **OOB write** |

`results/adv/ios265.txt` line 163, "Kernel" block:

| CVE | Apple impact wording | Apple description |
|---|---|---|
| `CVE-2026-28986` | "unexpected system termination" | race condition, additional validation |

So the task's "ANE race → write kernel memory = 65408" is wrong on the id:
`65408` is the overflow; the race with the write-kernel-memory consequence is
`84634`. This document keeps the real ids.

## 2. CVE-2026-84634 — Apple Neural Engine race (H16 kext) `[O]`

### 2.1 Component

`com.apple.driver.AppleH16ANEInterface` (the H16 on-SoC ANE kext for
`t8140`; the HAL sibling is `com.apple.driver.AppleT8140ANEHAL`). This is the
H16 kext, not the `AppleH11ANEInterface` used in the earlier iPhone14,6 work.
The ANE IOKit user client is app-openable (root16e lead 19) and is what a
CoreML/ANE client drives; the entitlement gate is not re-verified here.

### 2.2 Fix localization — the `_gated` → `_locked` conversion

Method: localize each function by its own embedded `__func__` cstring
(`lab/kc/ane_h16_diff.py`), bound it against the kext `__text` function-start
table (`decode_funcstarts`), and read the disassembly
(`lab/kc/ane_dump_adhoc.py`). `23E254`'s ANE `__text` is `0x10a0b8` (3577
funcs) and is size-identical to `26.6.1`; the rework lands at `27.0`/`24A446`
(`0x151df0`, 4959 funcs). `24A446` renames and splits the guard functions:

| `23E254` (`_gated`, one body, no lock) | VA | `24A446` (`_locked` body + thin dispatcher) | body VA |
|---|---|---|---|
| `ANE_ProgramInputsReady_gated` | `0xfffffff008a8a5d8` | `ANE_ProgramInputsReady_locked` (disp `0xfffffff008cbdcf4`) | `0xfffffff008d608ac` |
| `ANE_ProgramOutputSetEnqueue_gated` | `0xfffffff008a8a0d0` | `ANE_ProgramOutputSetEnqueue_locked` (disp `0xfffffff008cbdc04`) | `0xfffffff008d60300` |
| `ANE_MemoryMapRequest` (inline) | `0xfffffff0089a3714` | `ANE_MemoryMapRequest_locked` (disp `0xfffffff008c26148`) | `0xfffffff008c23bd0` |
| `ANE_MemoryUnMapRequest` (inline) | `0xfffffff0089a3a94` | `ANE_MemoryUnMapRequest_locked` (disp `0xfffffff008c28688`) | `0xfffffff008c28854` |

`24A446` also introduces a lock pool: the kext `__cstring` in `24A446` carries
`ANELockedResourcePool: Failed to allocate lock` (`0xfffffff007446f63`) and
`BondedNIDGenerator: Failed to allocate IORecursiveLock`
(`0xfffffff007446f0d`); neither string is in `23E254`. The `_gated` bodies in
`23E254` gate entry on a single flag byte (`ldrb w8,[x0,#0xa0]; tbz w8,#0` at
`0xfffffff008a8a604`) and then run unlocked; `24A446` moves the gate into a
dispatcher that routes into the lock-protected `_locked` body. The mechanism
changed from a single "gate" flag to a per-resource recursive lock — the
concurrency serialization is the fix.

Note (limitation): the direct `adrp`+`add` xref to the two lock strings is not
present; they are reached through a `__const` fixup table, so the exact
lock-acquire instruction (the `IORecursiveLock` lock call) is **not** isolated
in this pass. The `24A446` helpers `0xfffffff008d50d3c` / `0xfffffff008d50d64`
are **refcount** helpers, not the lock: they are `ldadd`/`ldaddal` `+1`/`-1`
`os_ref`-style retain/release on `[x0+8]`.

### 2.3 The "write kernel memory" store — caller vs kernel `[O]`

The protected path is the buffer-mapping-info parser
`processInputBufferMappingInfo` (`24A446` `0xfffffff008c2660c`, 358 insns),
carried by `ANE_MemoryMapRequest_locked`. The mapping record is part of the
compiled ANE program the caller submits; its `symbolIndex` field is
**caller-controlled** and is the only value that selects an address:

```text
24A446  processInputBufferMappingInfo  (VA in raw fileset image)
  0xfffffff008c266d4  ldr   w22, [x10]          ; symbolIndex  (caller-controlled value)
  0xfffffff008c26718  cmp   w8, w22            ; EQUALITY against record field — NOT a bound
  0xfffffff008c2671c  b.ne  <error>
  0xfffffff008c2679c  lsl   x10, x22, #4       ; symbolIndex * 16
  0xfffffff008c267a4  add   x12, x9, w10, sxtw ; [obj+0x20] + symbolIndex*16   (indexed read)
  0xfffffff008c26780  lsl   x10, x22, #9       ; symbolIndex * 0x200
  0xfffffff008c26788  add   x11, x9, w10, sxtw ; [obj+0x40] + symbolIndex*0x200 (indexed read)
  ...
  0xfffffff008c26a54  str   w22, [x12]         ; STOREBACK of symbolIndex, kernel-owned table
```

Classification:

- **Value**: caller-controlled. `w22` is `symbolIndex`, read out of the
  program's mapping record (`ldr w22,[x10]`), i.e. from the artifact the caller
  submits.
- **Destination**: kernel-owned. `x9`/`x12` are fields of the ANE program
  object (`[obj+0x20]`, `[obj+0x40]`, and the symbol table at `[x9+0x7f8]` /
  `[x9+0x7fc]`); the base never comes from user memory.
- **Exact instruction**: `str w22, [x12]` at VA `0xfffffff008c26a54`
  (file offset `0xbc2754` in `kernelcache.release.iPhone17,5`), preceded by the
  index arithmetic `lsl x10,x22,#4` / `add x12,x9,w10,sxtw` and
  `lsl x10,x22,#9` / `add x11,x9,w10,sxtw`. The `cmp x10,w10,sxtw` pairs in
  between are the PAC/sign-extension overflow idiom used to trap bad address
  arithmetic, **not** an index-vs-count bound.

Under `24A446` the store is guarded only by the equality `cmp w8,w22`; that is
why the target remains writable at the index boundary. The dedicated
count-bound check appears later, in `24B156` (see §3).

## 3. CVE-2026-84595 — ANE OOB write (the bound that 84634 lacks) `[O]`

Same function, later build. `24B156` `processInputBufferMappingInfo`
(`0xfffffff008ccb41c`, 434 insns = the "fixed shape"; `24A446` is the
vulnerable 358) inserts the index bound **before** the indexed paths:

```text
  0xfffffff008ccb4c0  ldr   w19, [x10]          ; symbolIndex
  0xfffffff008ccb4c4  ldr   w8,  [x22, #0x48]   ; totInputBuffers
  0xfffffff008ccb4c8  cmp   w19, w8
  0xfffffff008ccb4cc  b.hs  <error path>        ; <<< the bounds check Apple added
```

This is the H16 twin of the prior H11 finding
(`results/ane_symbolindex_write_localization_2026-11-28.md`: `cmp w19,[x22,#0x48]`
at `0xfffffff008a0c500`, sizes 358→434). Same field offset `[obj+0x48] =
totInputBuffers`, same growth 358→434. This is the "improved bounds checking"
fix (`84595`), distinct from the race (`84634`) and the overflow (`65408`).

## 4. CVE-2026-65408 — ANE integer overflow (rung R1 only)

`[I]` The ANE "integer overflow … improved input validation" fix is a third,
separate change in the same kext family. Not isolated in this pass: no
instruction-level candidate was pinned. Recorded so the ANE block is complete;
no claim.

## 5. CVE-2026-28986 — XNU kernel race `[O]/[I]`

### 5.1 Component and delta

Component: `com.apple.kernel` (XNU core), fixed in `26.5`/`23F77` by an
"improved … additional validation" change. The same `23E254`→`23F77` named
delta was already mapped for `28972`
(`root16e/findings/cve28972_23e254_23f77_named_delta_2026-12-03.md`), which
found the delta dominated by refactor/hardening noise.

### 5.2 Why the fixed function is not pinned `[O]`

Three register-aware scans over all named `23E254`↔`23F77` function pairs were
run against the name chain:

1. **New-lock-call scan** (resolve each `bl` target by *name* on each side, keep
   pairs whose callee set gains a lock/sync name, ratio ≥0.9): **1** hit, and it
   is spurious (`_task_hold_locked`). No changed function gains a lock call.
2. **Added-atomic scan** (pairs whose atomic/barrier opcode set grows): 13 hits,
   all explained as codegen, not semantic. Example `_kern_packet_clone_internal`:
   `23E254` already does an atomic CAS loop on the packet refcount at
   `[x8+0x2c]` (`ldr w9,[x8,#0x2c]; adds; cas w12,w10,[x11]`); `23F77` only
   re-expresses the same refcount bump as `ldadd` (`add x8,x8,#0x2c; mov w9,#1;
   ldadd w9,w8,[x8]`). Same for `_pp_metadata_dtor` (`cas`→`ldaddl`). Not fixes.
3. **Register-normalized structural scan** (strip register names, keep added
   cmp/branch or new named callee, ratio ≥0.9): 35 candidates. Each was checked:
   the exception-ports family (`_set_exception_ports_validation`,
   `_task_set_exception_ports`, `_thread_swap_exception_ports`) is register
   renaming only; `_task_policy_update_internal_locked` (+50) is register
   renaming plus a struct-field move (`[x0+0x5c0]`→`[x0+0x4a0]`);
   `_task_create_internal`'s "new" `_panic_proc_ro_task_backref_mismatch` call is
   present in `23E254` too (name-resolution artifact), and its other addition is
   `kalloc_type` migration.

Candidate matrix (all ratios ≥0.9, verified pairs):

| function | 23E254 VA | 23F77 VA | shape of change | reachability |
|---|---|---|---|---|
| `_ifnet_detacher_thread_cont` | `0xfffffff00a90d530` | `0xfffffff00a916c98` | gains `IORWLockWrite`+`IORWLockUnlock`+`kfree_type` — detach-vs-use race (panic/UAF shape) | **not** app-reachable from uid-501 (interface removal) |
| `_necp_update_client_result` | `0xfffffff00a9b3114` | `0xfffffff00a9bc828` | gains `IORWLockUnlock` + `_necp_buffer_write_tlv_if_different` (re-check under lock) | network policy path; app-influenced |
| `_icmp6_redirect_input` | `0xfffffff00aaeae54` | `0xfffffff00aaf4df8` | +4 cmp/br + acqrel | network-reachable |
| `_cfil_sock_udp_handle_data` / `_flow_divert_*` | — | — | +atomics / new locks | content-filter **entitlement-gated** |
| `_vm_map_copy_overwrite_impl` / `_vm_object_update` | — | — | +validation under `_vm_object_lock` | internal VM |

`[I]` Best-supported single candidate is `_ifnet_detacher_thread_cont` (it adds
a write lock around a free — the canonical race→UAF shape), but it is not
app-reachable, so it does **not** match "**An app may be able to** cause
unexpected system termination". Among app-reachable ones the strongest is
`_necp_update_client_result`. Neither is confirmed as `28986`.

### 5.3 UAF feasibility `[I]`

A "race condition addressed with additional validation" whose only impact is
"unexpected system termination" is consistent with two shapes:

- **check-then-use race**: a shared object is validated, then used, with a
  window in which another thread changes it. If the object is a refcounted
  allocation that a racing thread can free between the check and the use, the
  bug escalates from a panic to a **UAF**, and the re-allocation of the freed
  slot (free/realloc) turns it into a controllable type confusion. The
  `_ifnet_detacher_thread_cont` shape (write-lock + `kfree_type` added around a
  detach path) is exactly a lifetime fix of this class.
- **refcount race**: a non-atomic bump/drop that a concurrent thread can
  underflow — panics on the underflow counter, UAF only if the underflow is
  survivable.

Whether `28986` escalates to UAF cannot be decided without the pinned function;
the impact wording stops at "unexpected system termination", which argues the
published fix addressed the panic, not a demonstrated UAF.

## 6. Reproduce (host-only)

```text
# ANE kext localization / dump (raw fileset, no device)
venv/bin/python lab/kc/ane_dump_adhoc.py 24A446 com.apple.driver.AppleH16ANEInterface 0xfffffff008c2660c
venv/bin/python lab/kc/ane_dump_adhoc.py 24B156 com.apple.driver.AppleH16ANEInterface 0xfffffff008ccb41c
venv/bin/python lab/kc/ane_dump_adhoc.py 23E254 com.apple.driver.AppleH16ANEInterface 0xfffffff008a8a5d8

# core-kernel 23E254->23F77 race scans (name chain under the opencode temp dir)
venv/bin/python /tmp/structscan.py     # register-normalized structural delta
venv/bin/python /tmp/dump_pair.py _set_exception_ports_validation
venv/bin/python /tmp/fndiff2.py _task_policy_update_internal_locked

# filesets
lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5
lab/kc/26.5/23F77__iPhone17,5/kernelcache.release.iPhone17,5
lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5
lab/kc/27.2.1/24B156__iPhone17,5/kernelcache.release.iPhone17,5
```

## 7. Verdict and rung

Rung scale used here (campaign verification ladder; no numeric scale is defined
elsewhere in the repo): **R0** advisory only · **R1** component + fix build ·
**R2** fixed function(s) localized by name · **R3** exact instruction-level
change verified on both builds · **R4** caller-controlled value vs kernel-owned
destination classified · **R5** app-reachability established from the call graph
· **R6** device runtime confirmation (unavailable — host-only).

| CVE | rung | reachability |
|---|---|---|
| `CVE-2026-84634` ANE race | **R4** (R3 for the `_gated`→`_locked` conversion and the store; R4 for value/destination) | app-openable ANE IOKit user client; entitlement gate not re-verified |
| `CVE-2026-84595` ANE OOB write | **R3** (exact bound check at `24B156`) | same as above |
| `CVE-2026-65408` ANE integer overflow | **R1** | same kext; not isolated |
| `CVE-2026-28986` kernel race | **R2** (component + delta; fixed function unpinned) | app-reachable candidates exist (`_necp_update_client_result`); not confirmed |

`[O]` No new kernel read/write primitive. The ANE store is a caller-indexed
write into a kernel-owned ANE program table; it is **not** an
address-selectable arbitrary write (the destination base is kernel-owned; only
the index is caller-influenced and the underlying object is allocated by ANE),
so it does not by itself constitute a `kwrite` backend on this evidence.
