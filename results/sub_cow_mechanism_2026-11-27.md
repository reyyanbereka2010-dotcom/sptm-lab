# CVE-2026-112576 mechanism trace — what the pre-fix copy-on-read path actually does on 24A446

Date: 2026-11-27 · Scope: host-only static analysis. Device build **A = 24A446 / iPhone 14,6 /
iOS 27.0.1 / xnu-13432.2.10~2** (`~/sptm-resources/lab/kc/kernel-24A446.decompressed`);
post-fix **B = 24B119 / iOS 27.2 / xnu-13432.42.3~28**. No device run, no exploit construction.

**Verdict: INCONCLUSIVE.** The pre-fix copy-on-read path is *not* shown to be a write-shaped
primitive — every instruction of the copy-on-read (COR) action found in the device build *copies*
the page to the faulting (privileged) side and never writes to the source object or through to its
pager — but it is *not* benign either: the device build contains an app-reachable **kernel panic**
on the fault path (`External objects are not implemented for CoW`, vm_fault.c:2654) where 27.2
implements the missing case, and the advisory's "unexpected changes to copy-on-write memory" cannot
be tied to, nor excluded from, the code we were able to decode. The exact missing fact is named in
§5.4.

---

## 0. Method and new oracles (read this before trusting any name below)

The iOS images are stripped. This trace uses, for the first time in this lab, a **named twin of the
device's exact XNU train**:

| Oracle | Identity | Why it is valid |
|---|---|---|
| `kdk_270/.../kernel.release.t8122` + `.dSYM` | macOS 27.0 KDK, **xnu-13432.1.9~1** (26A434) | Same xnu train as the device (13432.2.10). At every site checked (predicate, its call block in vm_fault_internal, the vm_fault_page CoW block, the panic) the mac 27.0 code is **instruction-for-instruction identical** to A apart from data-VA immediates. Its dSYM has full DWARF: function names, parameter names, local-variable names + register/stack locations, and **source line numbers**. |
| `kdk_272/.../kernel.release.t8122` + `.dSYM` | macOS 27.2 KDK, xnu-13432.41.4~25 (26B123) | Named twin of B (13432.42.3): both new helpers, the new predicate signature, no panic string. |
| `mac_2672` (xnu-12377) | macOS 26.x KDK | Cross-check only. |
| public `apple-oss-distributions/xnu` (fetched `osfmk/vm/vm_fault.c`, `vm_object.c`, `vm_external.h`, …) | nearest public source of the same file family | source-level comments/line numbers; explicitly *approximate* vs 13432 — every semantic claim below is anchored on compiled instructions, source is cited only where the compiled twin confirms it. |

Names obtained this way are **KDK-structural transfers to a same-train twin**, not symbol claims on
the iOS image; each is used only where the call-site and call-target structure matched exactly.

Two corrections to the earlier lead's names, both from the new DWARF:

* **The big function that calls the predicate and `vm_fault_page`, A `0xfffffff00a2f2c2c`
  (3843 insns), is `vm_fault_internal`, not `vm_fault_enter`.** Its mac-27.0 twin at
  `0xfffffe0007420360` is the DWARF subprogram **`vm_fault_internal`** (decl `vm_fault.c:5084`);
  it contains both COR decision sites (`0xfffffe0007420ebc` inlined, `0xfffffe0007421b30` call),
  the `vm_fault_page` call (`0xfffffe00074212e0`, line 6918), and two calls to the out-of-line
  `vm_fault_enter` (`0xfffffe0007421bf4`, `0xfffffe0007422618`). `vm_fault_enter` is a *separate*
  small function (mac `0xfffffe0007424894..a9c`, decl `vm_fault.c:4340`; iOS twin not localised here
  — not needed). A's earlier label "vm_fault_enter @0x2f2c2c" is wrong; all A citations below say
  vm_fault_internal where it matters.
* The counter at A `0xadbc000+0xd38` is **`vm_copied_on_read`** (mac `0xfffffe0007d989b8`,
  DWARF `_vm_copied_on_read`).

Other named anchors established and used below (mac-27.0 addresses; iOS twins by instruction identity):

| A VA | mac 27.0 VA | name (KDK DWARF / dSYM) |
|---|---|---|
| `0xfffffff00a2fb630` (50 insns) | `0xfffffe0007429214` | `vm_fault_need_copy_on_read` (decl vm_fault.c:5052; params `map, top_object, cur_object`) |
| `0xfffffff00a2bee44` | `0xfffffe00073ebf8c` | `current_thread_ro` |
| `0xfffffff00a70cd88` | `0xfffffe00078e08a8` | `csproc_get_platform_binary` |
| `0xfffffff007c6f108` (global) | `0xfffffe00072877c0` | `kernproc` |
| `0xfffffff00ad940b90` (sentinel) | `0xfffffe0007d54128` | `kernel_pmap_store` |
| `0xfffffff00ad408e0` (global) | `0xfffffe0007cf10d8` | `vm_protect_privileged_from_untrusted` (int, decl vm_fault.c:131; boot-arg `PE_parse_boot_argn("vm_protect_privileged_from_untrusted", …)`; **value 1 in both shipped images**) |
| `0xfffffff00a32984c` | `0xfffffe00074571b0` | `vm_object_compressor_pager_state_get` |
| `0xfffffff00ad950c0` | `0xfffffe0007d547c0` | `vm_page_locks` (+0x40 index) |

Object/struct fields used below come from the mac-27.0 dSYM DWARF (bit offsets verified) and match
the iOS guard chain byte-for-byte:
* `vm_object` byte `0x75` bits 2 and 4 = **`pager_trusted`** (`vm_object_xnu.h:383`, bit 0x3aa) and
  **`internal`** (line 385, bit 0x3ac). The predicate's `tst #0x14` ⇒ `pager_trusted || internal`.
* `vm_object` byte `0xa8` bit 0 = **`code_signed`** (line 460, bit 0x540).
* `vm_map+0x58` = **`pmap`**; `vm_map+0xfa` (iOS) / `0xb2` (mac) bit 2 = **`cs_platform_binary`**
  (bit offset 0x592; iOS layout differs by 0x48 in this area).
* `vm_external_state_t` (public `osfmk/vm/vm_external.h:70-73`; the dSYM names the type and file):
  `VM_EXTERNAL_STATE_EXISTS = 1`, `VM_EXTERNAL_STATE_UNKNOWN = 2`, `VM_EXTERNAL_STATE_ABSENT = 3`.

---

## 1. Q1 — what the predicate's full path does, and what the two byte tests mean

Predicate A `0xfffffff00a2fb630` (guard chain + full path; 50 insns, identical to mac 27.0
`_vm_fault_need_copy_on_read`, only data VAs differ):

```
0x2fb630  bti c; mov x8,x0; mov w0,#0
0x2fb63c  cbz x1 → 0                              ; top_object == NULL → 0
0x2fb640  cmp x2,x1 : b.eq → 0                    ; cur_object == top_object → 0
0x2fb648  ldrb w9,[x2,#0x75]; tst #0x14; b.ne → 0 ; cur->pager_trusted || cur->internal → 0
0x2fb658  ldrb w9,[x2,#0xa8]; tbnz #0 → 0         ; cur->code_signed → 0
--- full path ---
0x2fb674  bl 0xa2bee44                            ; = current_thread_ro()
0x2fb678  ldr x0,[x0,#0x18]                       ; → current proc   (fallback: kernproc 0x7c6f108)
0x2fb680  bl 0xa70cd88                            ; = csproc_get_platform_binary(proc)
0x2fb6c8  ldr x16,[x17(map)+0x58]!; autda x16,0x250c<<48; cmp x16,#0xad940b90
                                                  ; map->pmap == &kernel_pmap_store
0x2fb6e8  ldrb w8,[x8(map),#0xfa]; tbnz #2 → accept ; map->cs_platform_binary
0x2fb688  adrp/ldr w8,[0xad408e0]; cset w0,ne     ; return vm_protect_privileged_from_untrusted != 0
```

Signature, from the mac-27.0 twin's DWARF (abstract DIE `0x004bbf1a`, decl `vm_fault.c:5052`):
**`static bool vm_fault_need_copy_on_read(vm_map_t map, vm_object_t top_object, vm_object_t cur_object)`**
(A's x0/x1/x2; call site register roles verified identical at A `0x2f4234-0x2f423c` vs mac
`0x7421b28-0x7421b30`).

Semantics, with the two byte tests now named:

* `[x2+#0x75] & 0x14` is a single-instruction test of **`cur_object->pager_trusted ||
  cur_object->internal`** — "the object found down the shadow chain has a trusted pager, or is a
  kernel-internal object". Either ⇒ **no** copy-on-read.
* `[x2+#0xa8] bit0` is **`cur_object->code_signed`**. On the device (A): code-signed ⇒ **no**
  copy-on-read. (27.2 changes exactly this gate — §4.)
* The full path after the guards is the "may this fault take the copy-on-read" test:
  * the **current process is a platform binary** (`csproc_get_platform_binary(current_proc())`,
    with `kernproc` substituted when `current_thread_ro()->[0x18]` is NULL), **or**
  * the **faulting map uses the kernel pmap** (`map->pmap == &kernel_pmap_store`, PAC-authenticated
    load of `map+0x58`), **or**
  * the map is flagged **`cs_platform_binary`** (`map+0xfa` bit 2 on iOS);
  * and then it returns the global **`vm_protect_privileged_from_untrusted != 0`**, which is
    **1 in the shipped device image** (verified earlier for A; mac 27.0 also ships 1).

So the full path = *"is this fault eligible for copy-on-read under the privileged-process
protection policy"*, and on the device the policy switch is on at boot. The predicate does not
touch any page or object — it only decides.

## 2. Q2 — the flag out of the predicate: what the fault path does differently

The caller is A `vm_fault_internal` (`0x2f2c2c..0x2f6838`), call at `0x2f423c`:

```
0x2f423c  bl 0xa2fb630                     ; vm_fault_need_copy_on_read(map, top_object, cur_object)
0x2f4240  cbz w0, 0x2f4280                 ; false → skip
0x2f4244  ldr x8,[0xadbc000+0xd38]; add; str   ; vm_copied_on_read++     (mac 27.0: 0x7d989b8)
0x2f4254  bl 0xa2bee44 / ldr x0,[x0,#0x18]      ; current proc  (fallback kernproc at 0x2f5948)
0x2f4260  bl 0xa70cd88; cbz w0, 0x2f5958        ; !platform-binary → kernel_map / platform_map counters
0x2f4268  mov w22,#1                            ; need_copy = TRUE
0x2f426c  str w8(=1),[sp,#0x11c]                ; need_copy_on_read = TRUE
0x2f4274  b 0x2f4288                            ; → RetryFault path
```

The twin in mac 27.0 (`0x7421b30-0x7421b68`) is the same instruction sequence, and its DWARF names
the two flag slots: **`need_copy` = w21/w22** and **`need_copy_on_read` = [sp+0x154] (mac) /
[sp+0x11c] (A)** — locals of `vm_fault_internal` (mac decl lines 5128/5131). The mac 27.0
`vm_copied_on_read_kernel_map` / `..._platform_map` counter selection is the `0x2f5948/0x2f5958`
continuation on A.

What the flags do (source confirmed by the compiled retry structure; compiler emits
`vm_map_lookup_and_lock_object(...)` at mac `0x74212e0`'s sibling sites, line 6918):

1. `need_copy = TRUE` ⇒ the fault **restarts from the top** (`goto RetryFault`, public
   vm_fault.c:5091-5100 / 6541-6570), and the retry calls
   `vm_map_lookup_and_lock_object(..., fault_type | (need_copy ? VM_PROT_COPY : 0), OBJECT_LOCK_EXCLUSIVE, ...)`
   (public vm_fault.c:4593-4599, comment: *"VM_PROT_COPY tells vm_map_lookup_and_lock_object() to
   deal with that even if this is not a 'write' fault"*).
2. A **read fault** is therefore re-executed as a **copy (COW-shaped) fault**: the page found down
   the shadow chain is *copied to the faulting side's object / its copy object*, and the faulting
   process maps the copy. Not one instruction in the COR path writes to, dirties, or pages out the
   **source** object's page; the only action on the source side is the routine
   `if (m->vmp_pmapped) pmap_disconnect(...)` after the copy (public vm_fault.c:2468-2471), which
   tears down stale mappings, not contents.
3. The copy destination and its bookkeeping: `copy_object = first_object->vo_copy`; a new page is
   grabbed, inserted into the copy object and filled with `vm_page_copy(m, copy_m)` (public
   vm_fault.c:2435-2471). mac 27.0's `vm_fault_page` contains exactly these calls
   (`_vm_page_grab_options` 0x7428548, `_vm_page_insert_internal` 0x7428568, `_vm_page_copy`
   0x7428574, `_pmap_disconnect` 0x74288fc); A is the same code (see §3).
4. `need_copy_on_read` is the persistent marker for the *reason* (COR) used by the tracing
   (`vm_fault_type_for_tracing(need_copy_on_read, …)`, DBG_COW_FAULT) and the `wired` re-check.

**Direction:** the effect is *isolation of the faulting (privileged) process from the untrusted
object* — the opposite of "make a change the faulting process shouldn't be able to make". The
page's source object keeps its page; the faulting side gets a private copy. This is the source's
own description: *"we want to perform a copy-on-read of that page, so that the mapped object gets a
stable copy and does not have to rely on the 'untrusted' object to provide the same contents if the
page gets reclaimed"* (public vm_fault.c:6519-6540).

## 3. Q3 — the A-only `External objects are not implemented for CoW` panic

Exact condition (A `vm_fault_page`, `0x2fadb4` `b.ne` → panic block `0x2fb1e4`):

```
0x2fad9c  ldrb w8,[x20,#0x75]; tbz w8,#1, → skip   ; x20 = object: skip unless pager_ready
0x2fada4  mov x0,x20; mov x1,x22
0x2fadac  bl 0x32984c                               ; = vm_object_compressor_pager_state_get(obj, offset)
0x2fadb0  cmp w0,#3
0x2fadb4  b.ne 0x2fb1e4                             ; state != VM_EXTERNAL_STATE_ABSENT(3) → PANIC
0x2fadb8  …                                         ; state ABSENT(3) → proceed with the local copy
                                                    ; (lck vm_page_locks, vm_page_activate, dirty, wakeup)
0x2fb1e4  [panic block]  ldr w8,[x21,#0x74] ubfx#0xc ; %i = x21->internal
0x2fb1f0  ldr w9,[x20,#0x74] ubfx#0xc               ; %i = x20->internal
0x2fb214  add x0, "External objects are not implemented for CoW. %p %i %i %llx %llx @%s:%d"
          w10 = 0xa5e (=2654)  → bl panic()
```

The same block exists in mac 27.0 (`0x7428a28-0x7428a40` → `0x7428dc4`, same string; the
`vm_object_compressor_pager_state_get` call maps to **vm_fault.c line 2644**, the panic to 2654 —
byte-for-byte the same code as A; kdk_272 has no such string at all).

Combination that reaches it:

* the page is being handled by `vm_fault_page`'s **copy machinery** (the CoW/copy path that
  `need_copy`/`VM_PROT_COPY` faults — i.e. **yes, the copy-on-read path drives exactly this**;
  `vm_fault_copy` reaches vm_fault_page too);
* the object involved is **pager-backed** (`pager_ready` set — an "external" object in this code's
  vocabulary) and its compressor/external state is **`VM_EXTERNAL_STATE_EXISTS(1)` or
  `VM_EXTERNAL_STATE_UNKNOWN(2)`** — i.e. the page's copy would have to be *initialized out to the
  object's external pager*; that operation is what the pre-fix code does not implement;
* `VM_EXTERNAL_STATE_ABSENT(3)` — the "page is local, nothing external to satisfy" case — is the
  only non-panicking case, and it proceeds as a plain local dirty copy.

So: **object/state = {pager-backed (pager_ready) copy-target object} × {EXISTS, UNKNOWN} ⇒ panic;
{ABSENT} ⇒ copy proceeds; non-pager-backed ⇒ check skipped and the ordinary copy proceeds.**
The copy-on-read path does **not avoid** this: COR faults are precisely the `need_copy` retries
that run this machinery, and the panic string's own source line (2654) sits inside it.
A panic is a DoS/availability effect — it does not write memory.

## 4. Q4 — what 27.2 actually changed

### 4.1 The predicate: same guards, new gate + new argument; returns a constant

B `0xfffffff00a337720` = mac 27.2 `_vm_fault_need_copy_on_read` (`0xfffffe0007424eac`), DWARF
signature (decl lines 5171-5174): **`(map, pmap, top_object, cur_object)`** — one more argument
than 27.0, with `pmap` **named**. Compiled B:

```
guard:  cbz x2 → 0 ; cmp x3,x2 → 0 ; [x3+0x75]&0x14 → 0      (x2=top_object, x3=cur_object)
0x337744  ldrb w8,[x3,#0xa8]; tbz w8,#0 → full path          ; code_signed==0 → allowed as before
0x33774c  cmp x1, &kernel_pmap_store                          ; NEW: pmap == kernel_pmap → full path
mac-27.2 refinement of the code_signed case:
          if cs_process_enforcement_enable != 0 → return 0
          if pmap->[0x6f].bit0 != 0 → return 0
          else → full path
full path: same priv triple (csproc → kernproc; map->pmap == kernel_pmap; map->cs_platform_binary)
          then returns **1** (hardcoded; A returned vm_protect_privileged_from_untrusted)
```

On the device the practical delta is: (i) code-signed objects are no longer categorically denied —
they are allowed when the pmap is the kernel pmap (or cs enforcement is off and a pmap flag is
clear); (ii) the decision no longer depends on the mutable boot-arg global (constant 1 instead).
Everything else in the predicate is a carry-over.

### 4.2 The copy machinery: the panic corner is *implemented*

New functions, named in the kdk_272 dSYM (both static, in **vm_fault.c**):

* **`vm_object_get_locked_copy(vm_object_t object, vm_object_t *copyp, …) -> bool`**
  (decl line 1102; local `copy_object`) — obtain and lock the object's **copy object**
  (`vo_copy`), the receptacle for the pushed page.
* **`vm_page_push_to_copy(vm_page_t page, vm_object_offset_t offset, vm_object_offset_t *copy_offset_p, …)`**
  (decl ~line 1140s; local `offset`) — push the page into the copy object; this is the operation
  that, for a pager-backed copy object, performs the "initialize" hand-off to the external pager
  (the 27.0 code panics where this is needed; the fixed source equivalent is
  `SET_PAGE_DIRTY(copy_m); vm_pageout_initialize_page(copy_m);`, public vm_fault.c:2490-2515).
  Tri-state result: `1` → proceed (wakeup/activate), `2` → special path, else cleanup.
* cleanup wrapper B `0xfffffff00a33b9f4`.

Wiring on B (verified against named mac-27.2 twins):

```
B vm_fault_page 0x33abc4: sub x1,x29,#0x60 ; x0=x21 ; bl 0x33c1ac (get_locked_copy)
                0x33abe0: x2=sp+0xa0 ; x0=x25(page) ; bl 0x33c2a8 (push_to_copy) ; cmp #2/#1 else cleanup
                (= mac 27.2 vm_fault_page 0x74286ec..0x742871c, names above)
B vm_object_update 0x3320b0/0x3320d0: same call pair
                (= mac 27.2 vm_object_update 0x741f974/0x741f98c; plus inlined vm_object_pl_req
                   begin/end accounting)
```

**What this does to ownership/state:** the copied page's contents are committed to the copy
object's backing pager as the object's initial data (`initialize` push) instead of panicking — the
copy object *owns* the page's data from then on; the source object is untouched. **What the
pre-fix code failed to do:** implement exactly that corner — A can only handle the
`VM_EXTERNAL_STATE_ABSENT` copy (local, dirty, activate); for `EXISTS`/`UNKNOWN` it takes the
kernel down (`panic`), and never calls any `vm_pageout_initialize_page` equivalent inside
`vm_fault_page` (mac 27.0's `vm_fault_page` contains no such call; the call appears only via the
new helper in 27.2).

---

## 5. Verdict

### 5.1 Not PRIMITIVE-DIRECTION

No write-shaped effect on memory the faulting process should not be able to change was found:

* the COR action converts a read fault into a **copy** for the faulting (privileged) side
  (§2) — destination = the faulting side's own object/copy object;
* no store to the source object's page, no dirty-marking of the source page, no write-through to
  the source object's pager exists in the decoded path (the only source-side action is the routine
  `pmap_disconnect` of a pmapped source page after the copy);
* the one app-reachable anomalous behavior that *is* demonstrable is a **kernel panic** (DoS), not a
  memory mutation (§3).

### 5.2 Not BENIGN

* the pre-fix device build contains an app-reachable kernel panic on the page-fault path
  (`vm_fault.c:2654`, string present only in A/mac-27.0, absent in B/mac-27.2);
* the fix is not cosmetic: 27.2 implements the previously panicking copy case and rewires both
  `vm_fault_page` and `vm_object_update`;
* the predicate delta *widens* COR acceptance (code-signed objects under kernel pmap; constant 1
  instead of the global) — consistent with "the protective copy was not being taken where it
  should be", i.e. with the advisory's *"unexpected changes to copy-on-write memory"* being about a
  **privileged victim's** COW memory being changeable/incorrectly-shared — but that reading is
  *not proven* by anything decoded here (see 5.4).

### 5.3 Minimal app-side reachability (trigger shape, not an exploit)

An app reaches the machinery with an ordinary memory layout, no special entitlements:

1. set up a COW chain: `mmap` a region, then split it so the fault traverses a shadow chain
   (e.g. `fork()` or a second mapping sharing the object); any file/anon object whose page ends up
   in a `cur_object` with `pager_trusted==0`, `internal==0`, `code_signed==0` qualifies;
2. have the **faulting** process be a platform binary (or fault through a kernel/platform map) so
   the predicate's full path passes — the policy global is 1 on the device;
3. **read** the page: `vm_fault_need_copy_on_read` returns 1 → `need_copy`/`need_copy_on_read` set →
   `vm_copied_on_read++` → RetryFault with `VM_PROT_COPY` → the copy machinery runs in
   `vm_fault_page`;
4. to reach the **panic**, the copy must need the external-object push (`pager_ready` object with
   external state EXISTS/UNKNOWN — the `vo_copy`/object-copy flows); the fault then panics instead
   of copying (a segmentation of availability, not a memory write).

The instruction-level chain for steps 1-3 is fully cited above; step 4's exact user-visible
operation that reliably lands in the `EXISTS/UNKNOWN` corner is **not** established (see 5.4).

### 5.4 The fact that is missing (why INCONCLUSIVE)

What cannot be decided from these binaries: the **source-level control flow of the 27.0-train
`vm_fault.c` around lines 2640-2660 and the same code in `vm_object_update`**, i.e. whether *every*
app-reachable external-object copy attempt ends in the panic (making the pre-fix delta a pure DoS),
or whether some class of faults completes **without** the copy — the unisolated-share case that
would make an untrusted object able to change a privileged process's COW memory and match the
advisory's wording. The compiled evidence is consistent with both: the ABSENT branch does copy
locally, the EXISTS/UNKNOWN branch panics, and the mainstream internal-object copy path was not
instruction-individually certified here (A's inline copy sequence is the same source as mac 27.0's
named `grab/insert/copy/pmap_disconnect` block but was not byte-compared end-to-end). Deciding it
requires the 13432.1.x/13432.2.x `vm_fault.c` source (or a symbolicated build of A) — not more
guessing on this image pair.

### 5.5 Artifacts

* `lab/kc/kdkdis.py` (new): disassemble a KDK kernel with dSYM symbol annotation.
* scratch tooling used: `~/.hermes/cache/scratch/cow/{scan_bl.py,strxref.py,mac_internal_scan.py}`
  and downloaded KDK symbol dumps `~/sptm-resources/lab/tmp_work/kdk{2672,270,272}_t8122_syms.txt`.
* fetched public sources: `~/.hermes/cache/scratch/cow/{vm_fault.c,vm_object.c,vm_external.h,v_object_xnu.h}`.
