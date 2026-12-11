# CVE-2026-112576 — attacker side: can an app set up the sharing the mechanism needs?

Date: 2026-11-27 · Scope: host-only static analysis (device thermally unavailable).
Builds: **A = 24A446 / iOS 27.0.1 / xnu-13432.2.10~2 (device, vulnerable)** ·
**B = 24B119 / iOS 27.2 / xnu-13432.42.3~28 (post-fix)** · **B′ = 24B156 / 27.2.1**.
Oracles: macOS KDK 27.0 twin (`kernel.release.t8122`, xnu-13432.1.9~1) — instruction-identical to A at every
site here; macOS KDK 27.2 twin (xnu-13432.41.4~25) for B; public source `xnu-main` + `xnu-12377.121.6`
(nearest public drops; both still **pre-fix** — the fix exists only in the 13432.42.x binaries).

**Verdict: TRIGGER-PLAUSIBLE** — every app-side step of a concrete sequence is expressible by an ordinary
sandboxed app (no entitlement), and every VM building block is source-verified; the one link not closed in
this pass is a named in-the-shipped-image consumer that turns the app's OOL copy into a kernel-pmap fault
(IOKit sets this up generically; concrete drivers are out of the source tree). Details and residuals in §4-5.

---

## 1. Q1 — the device's exact condition set (A = 24A446)

`vm_fault_need_copy_on_read` @ `0xfffffff00a2fb630` (50 insns; mac-27.0 twin `_vm_fault_need_copy_on_read`
@ `0xfffffe0007429214` is mnemonic-for-mnemonic identical apart from data VAs and the map-flag offset —
verified by disassembling both). Full body:

```
0x2fb630  bti c
0x2fb634  mov x8, x0                        ; save map
0x2fb638  mov w0, #0                       ; default answer: 0
0x2fb63c  cbz x1, 0x2fb6ac                 ; [T1] top_object == NULL            -> 0
0x2fb640  cmp x2, x1
0x2fb644  b.eq 0x2fb6ac                    ; [T2] cur_object == top_object      -> 0
0x2fb648  ldrb w9, [x2, #0x75]
0x2fb64c  mov w10, #0x14
0x2fb650  tst w9, w10
0x2fb654  b.ne 0x2fb6a8                    ; [T3] (pager_trusted|internal)      -> 0
0x2fb658  ldrb w9, [x2, #0xa8]
0x2fb65c  tbnz w9, #0, 0x2fb6a8            ; [T4] code_signed                   -> 0   <-- the term
        ---- full path (T1-T4 all passed) ----
0x2fb674  bl 0xa2bee44                     ; current_thread_ro()
0x2fb678  ldr x0, [x0, #0x18]              ; -> current proc (RO-thread field)
0x2fb67c  cbz x0, 0x2fb6b0                 ; fallback: kernproc (0x7c6f108+0x108)
0x2fb680  bl 0xa70cd88                     ; csproc_get_platform_binary(proc)
0x2fb684  cbz w0, 0x2fb6c0                 ; not platform -> map-side tests
0x2fb688  adrp x8, ...0xad40000; ldr w8, [x8, #0x8e0]   ; vm_protect_privileged_from_untrusted
0x2fb690  cmp w8, #0; cset w0, ne          ; [T5] return (global != 0)   (image: 1)
0x2fb6b0  kernproc fallback: ldr x0,[0x7c6f108+0x108]; bl csproc_get_platform_binary; cbnz -> T5
0x2fb6c0  mov x8, x19; mov x17, x19
0x2fb6c8  ldr x16, [x17, #0x58]!           ; map->pmap
0x2fb6d0  movk x17, #0x250c, lsl #48; autda x16, x17
0x2fb6d8  adrp x9 ...0xad94000; add x9, #0xb90        ; &kernel_pmap_store
0x2fb6e0  cmp x16, x9; b.eq 0x2fb688       ; [T6] map->pmap == kernel_pmap_store -> T5
0x2fb6e8  ldrb w8, [x8, #0xfa]; tbnz w8, #2, 0x2fb688 ; [T7] map->cs_platform_binary -> T5
0x2fb6f0  mov w0, #0; b 0x2fb698           ; else 0
```

Call site (the only one in A), inside `vm_fault_internal` @ `0x2f2c2c` (A's earlier name "vm_fault_enter" is
wrong for this function; it is `vm_fault_internal`), `0x2f41f4-0x2f423c`:

```
0x2f41f4  ldr x2, [sp, #0xc0]              ; (lookup object on the stack)
0x2f41f8  cbz x23, skip                    ; [C1] m (the faulting page) != VM_PAGE_NULL
0x2f41fc  ldr x8, [sp, #0x148]             ; fault_info
0x2f4200  ldr w8, [x8, #0x28]
0x2f4208  tbnz w8, #8, skip                ; [C2] fault_info->no_copy_on_read == FALSE
0x2f41e8..  ldr w8,[sp,#0x11c]; tbnz w8,#0 -> already need_copy_on_read (no re-entry)
0x2f4218  ldr x19, [x28, #0xe8]            ; arg0 = map
0x2f421c  ldr w8, [x23, #0x1c]
0x2f4220  mov x9, #0xffdc00000000; movk x9,#0xffff,lsl#48
0x2f4228  add x9, x9, x8, lsl #6; csel x2, xzr, x9, eq  ; arg2 = VM_PAGE_OBJECT(m) (idx<<6 | base)
0x2f4234  mov x0, x19; mov x1, x21         ; arg1 = top_object
0x2f423c  bl 0xfffffff00a2fb630            ; OLD copy-on-read decision
```

**Condition set, in the order actually tested** (each with its instruction):
1. `top_object != NULL` — `cbz x1` (else 0).
2. `cur_object != top_object` — `cmp x2,x1; b.eq` (else 0).
3. `(cur_object->[0x75] & 0x14) == 0` — `ldrb w9,[x2,#0x75]; tst #0x14; b.ne` (else 0).
4. `cur_object->[0xa8] bit0 == 0` — `ldrb w9,[x2,#0xa8]; tbnz w9,#0` (else 0). **This single bit is the
   entire code-signing condition; there is no companion test.**
5. Full path (only if 1-4 pass): current proc (or `kernproc` fallback) is a platform binary
   (`csproc_get_platform_binary`) **or** `map->pmap == &kernel_pmap_store` (PAC-authenticated `[map+0x58]`)
   **or** `map->[0xfa] bit2` (`cs_platform_binary`), **and then** the result is
   `vm_protect_privileged_from_untrusted != 0` (`0xfffffff00ad408e0`, shipped value **1**).
6. Caller-side: `m != NULL`, `fault_info->no_copy_on_read == FALSE`; `need_copy_on_read` not already set.

**No code-signing-enforcement term exists in A** — CONFIRMED (refutes the opposite): the predicate performs
exactly two calls (`current_thread_ro` `0xa2bee44`, `csproc_get_platform_binary` `0xa70cd88`) and no other
loads; the call site adds only the two NULL/flag guards above; nothing anywhere in the chain reads
`cs_process_enforcement_enable`, a pmap cs-enforcement flag, or any proc enforcement field.

**Field meanings (KDK DWARF / matching headers):** `vm_object` byte `0x75` bit2 = `pager_trusted`
(source header comment: true for objects backed by trusted pagers — set TRUE only via
`memory_object_mark_trusted()` and for default/compressor pagers: `memory_object.c:1681`,
`vm_object.c:4460`), bit4 = `internal` ("created by the kernel / default memory manager");
the one-instruction `tst #0x14` tests both. Byte `0xa8` bit0 = `code_signed` ("pages are signed and
should be validated; the signatures are stored with the pager" — `vm_object_xnu.h:330`), set through the
`memory_object_signed()` control call (`memory_object.c:1793-1806`) i.e. by the pagers that carry
signatures (vnode pager for signed files/dylibs, dyld shared-region pager).
(Household names: `pager_trusted`/`internal`/`code_signed`; offsets confirmed by the earlier DWARF audit
and consistent with `xnu-main/osfmk/vm/vm_object_xnu.h` lines 226/237/330.)

## 2. Q2 — the fix in B (24B119; B′ 24B156 is byte-identical)

B `0xfffffff00a337720` (52 insns) vs A on the code-signed branch:

```
A 0x2fb658:  ldrb w9,[x2,#0xa8]; tbnz w9,#0 -> return 0        ; code_signed -> NEVER copy-on-read
B 0x337744:  ldrb w8,[x3,#0xa8]
B 0x337748:  tbz w8,#0, 0x337768            ; code_signed==0 -> full path (as A)
B 0x33774c:  adrp x8, ...0xadd8000; add x8,#0xc50              ; 0xfffffff00add8c50
B 0x337754:  cmp x1, x8
B 0x337758:  b.eq 0x337768                  ; NEW: arg1(pmap) == &kernel_pmap_store -> full path
B 0x33775c:  mov w8,#0 -> return 0          ; else (as A) no copy-on-read
```

* The added term is a **pmap-identity test on the new second argument**. The mac-27.2 DWARF names the new
  signature `vm_fault_need_copy_on_read(map, pmap, top_object, cur_object)` (decl `vm_fault.c:5170-5174`);
  B's two call sites are in `vm_fault_internal` (`0x333d74`, `0x334aa0`; A has one, `0x2f423c`), and the
  full path in B returns constant 1 (A returned the boot-arg global; both ship enabled).
* **No callee gained an enforcement read:** predicate callees are `current_thread_ro` `0xa2ff24c` and
  `csproc_get_platform_binary` `0xa7503c0`; the csproc function set is identical 27.0→27.2 except the
  removal of `csproc_get_platform_path` (nm diff of KDK twins). B `vm_fault_enter` (`0x3377f0`, mac-27.2
  twin `_vm_fault_enter` `0x7424f90`) contains no second copy of the decision; the 52-insn predicate is the
  whole iOS delta for the decision.
* **The macOS 27.2 twin of the same function DOES add the enforcement tests** (same source line family —
  `vm_fault.c` decl 5170, same guard chain), immediately after the identical kernel-pmap escape:

```
mac27.2 0xfffffe0007424ee4:  adrp x8, ...0x7d58000; add x8,#0x1e8 ; &kernel_pmap_store (27.2)
mac27.2 0xfffffe0007424eec:  cmp x1, x8; b.eq full path
mac27.2 0xfffffe0007424ef4:  adrp x8, ...0x720e000
mac27.2 0xfffffe0007424ef8:  ldr w8, [x8, #0x17c]        ; _cs_process_enforcement_enable
mac27.2 0xfffffe0007424efc:  cbnz w8, return0            ; enforcement ON  -> no copy-on-read
mac27.2 0xfffffe0007424f00:  ldrb w8, [x1, #0x6f]
mac27.2 0xffffffff...4f04:   tbnz w8, #0, return0        ; pmap cs-enforcement flag -> no copy-on-read
mac27.2 0x7424f08:           full path                    ; else -> copy-on-read allowed
```

  Callee/field names: global **`_cs_process_enforcement_enable`** (nm: `fffffe000720e17c`, present in both
  27.0/27.2 KDKs; defined `bsd/kern/kern_cs.c:124`, read-only sysctl `vm.cs_process_enforcement`;
  "On iOS and related, both [system and process] are set by default"), and the pmap field read at
  **`pmap+0x6f` bit0** through the new `pmap` argument (the same byte the mac 27.2 tail re-tests via
  `map->pmap`). So:

**Answer to "does B add a code-signing-enforcement test A lacks?"**
- **macOS 27.2: YES** — `cs_process_enforcement_enable` (global) and `pmap[+0x6f]` bit0, plus the kernel-pmap escape.
- **iOS B (24B119 and 24B156): NO explicit enforcement read** — the only added term is
  `pmap == &kernel_pmap_store`. This is the mac form *degenerated for platform policy*: with process
  enforcement always enabled (iOS), the mac logic "skip iff code-signing enforcement covers this fault"
  reduces exactly to "skip unless the fault is a kernel-pmap fault" — i.e. the iOS-visible hole that the
  fix closes is the **kernel-pmap (kernel context) case**; the mac-only extra cases are enforcement-off
  and non-cs-enforced pmaps, which macOS has and iOS does not expose to apps.
- Interpretation (supported by the source comment, `vm_fault.c:6531-6536`): skip copy-on-read for a
  code-signed object **only when code-signing re-validation actually applies to the fault context**
  ("we can rely on code-signing to re-validate the page if it gets evicted and paged back in"); a
  kernel-pmap fault has no such validation, so it must copy-on-read.

Secondary component (recap, see `sub_cve_112576_cow_fix.md` §3): B also implements the external-object
CoW push (`vm_object_get_locked_copy` `0xa33c1ac` / `vm_page_push_to_copy` `0xa33c2a8`), replacing A's
`"External objects are not implemented for CoW"` panic (`0xa2fb214`), wired in B `vm_fault_page`
(`0x33abd0/0x33abe8`) and B `vm_object_update` (`0x3320b0/0x3320d0`).

## 3. Q3 — attacker side: the required sharing, and what can produce it

Requirements imposed by the mechanism (union of A's compiled guards and the fixed case):

* **R1 shadow position**: the victim's fault lookup must resolve the page in `cur_object != top_object`
  (a real shadow/copy chain, not a direct mapping).
* **R2 object class**: `cur_object` must have `pager_trusted==0`, `internal==0` (pager-backed "untrusted"
  objects: vnode objects of files/dylibs, external memory objects; NOT default-pager/anon objects) and
  **`code_signed==1`** (A's skip fires only for these).
* **R3 victim context**: privileged = platform binary proc, or `map->pmap == kernel_pmap_store`, or
  `map->cs_platform_binary`; and — for the case the 27.2 fix actually changes — **a context where
  code-signing page re-validation does not apply** (= kernel-pmap faults on iOS; + non-enforced pmaps on
  macOS). Re-validation is a per-page, vnode/UBC-tied mechanism
  (`vmp_cs_validated`, `vnode_pager_cs_check_validation_bitmap` `bsd_vm.c:624`), so a kernel read of a
  shadow page is exactly the un-revalidated case.
* **R4 mutation**: the app must be able to change what the object serves later (the COR exists so the
  privileged side "does not have to rely on the untrusted object to provide the same contents if the page
  gets reclaimed and has to be paged back in").

**What actually generates shadow chains (source-verified):** `vm_map_copyin_internal`
(`vm_map.c:12314`) — `vm_object_copy_slowly` (12776) / `vm_object_copy_delayed` (12795) create copy
objects that lazily satisfy reads from the *source object* (copy lists / `vo_shadow`). This is the
mechanism behind every cross-process COW handoff. Direct mappings (`mmap` file, XPC-shared entries,
`vm_remap` of one's own memory) give `cur == top` (R1 fails). Submap traversal changes the map, not
`cur_object` — it does not produce the R1 position by itself.

**The IPC machinery that turns app pages into copy objects** (this is the crux, all in `xnu-main`):
* `ipc_kmsg_copyin_ool_descriptor` (`ipc_kmsg.c:2315`): an app's OOL memory (non-physical-copy path) →
  `vm_map_copyin(map /* = sender's map */, dsc->u_address, length, dsc->deallocate, &copy)` — the message
  carries a **vm_map_copy whose copy objects shadow the sender's object**. (Only large physical-copy
  non-deallocate goes through a kernel-owned copy instead, `ipc_kernel_copy_map`.)
* Receiver side: `ipc_kmsg_copyout_ool_descriptor` (`ipc_kmsg.c:3803`) → `vm_map_copyout_size(map, …)` on
  the **receiver's** map; the receive path uses `map = current_map()` (`mach_msg.c:284`, `660`). For a
  **kernel thread** (kext) receiver, `current_map()` is `kernel_map` → **kernel pmap**. The copy objects
  land in a kernel map; the kernel's first read of a not-yet-materialized page walks copy object →
  shadow → **the app's object** (= R1+R2+the pmap of R3).
* IOKit consumes client OOL through the same shapes: `IOUserClient.cpp` builds
  `args.structureInputDescriptor = IOMemoryDescriptor::withAddressRange(ool_input, ool_input_size,
  kIODirectionOut | kIOMemoryMapCopyOnWrite, current_task())` (`IOUserClient.cpp:5303-5308`) — a **COW
  mapping of the client's OOL memory** handed to drivers, which commonly read it via
  `getBytesNoCopy()`/`map()` (kernel-map mappings).

**Candidate evaluation** (victim side; per the R1-R4 filter):

| # | Operation (API) | R1 shadow? | App reaches privileged victim? | code_signed object? | Matches iOS-B fix? |
|---|---|---|---|---|---|
| 1 | `mmap` of own file vs system file (197) | No — `cur==top`; own files are not code_signed either | — | No | — |
| 2 | `MAP_SHARED` file mapping / page cache | No — direct file object | — | App files: no; app bundle: yes but direct | — |
| 3 | `fork`/`posix_spawn` (2) | Yes (needs_copy + shadow-on-write) | **No** — chains only within the app's own lineage; a platform process cannot be made a child of the app's objects | trivial to be signed | — |
| 4 | dyld shared cache pages | no chain into app objects; object system-owned | — | yes | ✗ (app cannot change them) |
| 5 | `vm_remap`/memory-object into another process | into same task: no; into victim: requires victim task port (`task_for_pid`) — not an app capability | No (entitlement) | — | — |
| 6 | XPC/`mach_msg` OOL to a **platform daemon** | **Yes** — copy objects shadow the app's object; daemon faults them | Yes (any app→daemon IPC) | app bundle pages: yes (via memory entry) | **No** — iOS B keeps the skip for user maps; enforced receivers are covered by page re-validation; not the fixed case |
| 7 | POSIX shm / mach shared memory (`shm_open`) | name-based objects are kernel/default-pager objects (`pager_trusted`/`internal`) | — | no | ✗ (guard [T3] rejects) |
| 8 | privileged process loading a bundle/plugin from an app-writable path | No — direct file mapping (`cur==top`) | — | possible but direct | ✗ |
| 9 | **OOL consumed by the kernel** (`mach_msg` OOL / `io_connect_method` OOL to a kext-serviced port): receiver copyout into `kernel_map` (`current_map()` of a kernel thread) or IOKit's kernel-side COW wrapper of the client's OOL input | **Yes** — copy object shadows the app's object | **Yes at the API level** (io_connect/mach_msg are open to sandboxed apps for public services) | app's own signed binary/dylib drawn via `mach_make_memory_entry_64` | **Yes — exactly the `pmap == kernel_pmap_store` case the iOS fix adds** |

**Surviving sequence (T1 — the one the fix shape selects):**
1. `mmap` a page range of the app's **own code-signed** content (its bundle executable/dylib, or any
   signed page it maps) read-only.
2. `mach_make_memory_entry_64(mach_task_self(), &size, <that range>, VM_PROT_READ, &entry, &entry_size)`
   — a read-only memory entry over a **code-signed** object (no entitlement required for own-memory
   entries). Alternatively obtain it implicitly via `io_connect_method`'s OOL input descriptor.
3. Send the descriptor to a consumer whose handling maps/reads it in a **kernel context**: a
   `mach_msg` OOL to a kext-serviced port (kernel-thread receiver → copyout into `kernel_map`), or
   `IOConnectCallStructMethod`/`io_connect_method` with large OOL input (IOKit wraps it with
   `kIOMemoryMapCopyOnWrite` and the driver reads it through a kernel mapping). The receiver's map then
   holds copy objects whose shadow is the app's code-signed object (R1+R2; kernel pmap = R3).
4. The kernel read fault takes the COR decision: in **A**, `[cur+0xa8] bit0 == 1` → predicate returns 0 →
   **no copy-on-read** → the kernel keeps resolving those pages from the app's object.
5. Mutation (R4): the app changes what its object serves — the natural mechanism is a write to the
   backing file of the signed object it owns (its bundle dylib/binary — files it owns; writes update the
   UBC/page-cache pages shared by the object), or any equivalent repopulation of the object backing. In
   **A** the kernel's view follows the change ("unexpected changes to copy-on-write memory" with a
   privileged reader); in **B** step 4 takes the copy-on-read for the kernel pmap and the kernel keeps a
   stable copy.

## 4. Verdict and residuals

**TRIGGER-PLAUSIBLE.** The sharing CVE-2026-112576 needs does **not** require a capability an app lacks:
- the app-side primitives are ordinary (own-memory `mach_make_memory_entry_64`, `mach_msg`/IOKit OOL,
  no entitlement);
- the shadow-chain mechanics (copy objects over the sender's object, receiver-map copyout,
  `current_map()` = `kernel_map` for kernel receivers) are source-verified;
- the fix that exists in B is shaped precisely for the kernel-pmap variant of this sequence, which is
  strong evidence that this is the intended reachable case.

Residuals (not closed in this pass; they are verification tasks, not known blockers):
1. **Consumer link**: no specific shipped kext was pinned that (a) receives app OOL and (b) reads it via a
   kernel-pmap mapping (either a kernel-thread `mach_msg` receiver or a user client whose OOL input is
   kernel-mapped). IOKit provides the machinery generically (`structureInputDescriptor` over the client
   OOL with `kIOMemoryMapCopyOnWrite`); the concrete driver is outside the available source tree.
2. **Mutation liveness**: writing the app's own signed backing (e.g. a bundle dylib it owns) while it is
   mapped — file permissions/sandbox allow it in principle; whether iOS gates writes to currently-mapped
   signed files, and the exact page-cache invalidation semantics, need a device check.
3. No device run (device thermally unavailable); all claims are static.

If residual (1) is disproven (no kernel-side consumer reachable by apps consumes OOL via kernel mappings),
the verdict degrades to **INCONCLUSIVE/REQUIRES-PRIVILEGE** for the kernel variant — but not to
"app cannot share its object": candidate 6 (app OOL to a platform daemon) stays real; it is just not the
case 27.2 changes on iOS.

## 5. Evidence index (all first-hand this pass unless marked)

* A predicate `0xfffffff00a2fb630` + call site `0x2f423c` (full disassembly §1); mac-27.0 twin
  `0xfffffe0007429214` (identical).
* B predicate `0xfffffff00a337720` + two call sites `0x333d74`/`0x334aa0`; B′ `0xfffffff00a337720`
  byte-identical; B `vm_fault_enter` `0x3377f0` (= mac-27.2 `_vm_fault_enter` `0x7424f90`).
* mac-27.2 predicate `0xfffffe0007424eac` incl. `cs_process_enforcement_enable` read
  (`0xfffffe000720e17c`) and `pmap+0x6f`; mac-27.2 call sites `0x7421544`, `0x7422ee4`.
* nm diffs: `csproc_*` sets 27.0 vs 27.2 (only `csproc_get_platform_path` removed);
  `_cs_process_enforcement_enable` present in both KDKs.
* Source: `vm_fault.c:6514-6537` (comment+code, both public trees pre-fix);
  `vm_object_xnu.h:226/237/330`; `memory_object.c:1793-1806` (`memory_object_signed`),
  `memory_object.c:1681`, `vm_object.c:4460` (pager_trusted setters);
  `vm_map.c:12314/12776/12795` (`vm_map_copyin_internal`, copy_slowly/copy_delayed);
  `ipc_kmsg.c:2315` (copyin OOL → `vm_map_copyin(sender map, …, deallocate, ©)`),
  `ipc_kmsg.c:3803` (copyout OOL → `vm_map_copyout_size(receiver map, …)`),
  `mach_msg.c:284/660` (`map = current_map()`);
  `iokit/Kernel/IOUserClient.cpp:5303-5308` (`withAddressRange(…, kIOMemoryMapCopyOnWrite, current_task())`);
  `bsd_vm.c:624`, `vm_upl.c:731` (code-signed page validation paths);
  `kern_cs.c:111-124/347-371` (enforcement flags semantics).
* Prior reports for the secondary component and the COR action semantics:
  `results/sub_cve_112576_cow_fix.md`, `results/sub_cow_mechanism_2026-11-27.md`,
  `results/cow_copy_on_read_default_on_2026-11-27.md`.
