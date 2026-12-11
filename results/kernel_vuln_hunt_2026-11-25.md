# Kernel vulnerability hunt — iOS 27.0.1 (24A446) → 27.2 (24B119)

Date: 2026-11-25 · Targets: `lab/kc/kernel-24A446.decompressed` (A, vulnerable
device build) and `lab/kc/kernel-24B119.decompressed` (B, fixed reference).
Host-only static work plus one attempted device session (blocked: device off
USB). No kread/kwrite is claimed anywhere in this document.

Method follows the lab's `ios-kernel-krw-hunt` skill: one primitive class at a
time, ranking only after both-build disassembly; register **and** immediate
masking before counting a delta as a code change; six gates for every UAF;
reachability named as an exact userland gate.

---

## 0. Bottom line

| Rank | Site (A → B) | Class | Verdict |
|---|---|---|---|
| 1 | `_fill_procworkqueue` `0xfffffff00a6fa200` → `0xfffffff00a73d66c` | UAF (workqueue) | **real pre-fix UAF**; DoS/corruption only (gate 6); app syscall gate exists, race unproven → **cannot-determine** for exploitation |
| 2 | `ptmx_kqops_*` cluster `0xfffffff00a7a38a0…0xa7a3d10` (detach `0xa7a3c00` → `0xa7e7590`) | UAF (pty knote hook) | **real pre-fix UAF**; DoS/corruption only (gate 6); `/dev/ptmx` gate shut on device (0/411,384) |
| 3 | codec copy routine `0xfffffff0088cdff8` → `0xfffffff0088fb458` (+ byte-identical twin in `DiskImages.UDIFDiskImage` `0xfffffff0099f0df8` → `0xfffffff009a2dc58`) | OOB candidate (new bound in decompression) | **cannot-determine** — a genuine new guard, but no A-side OOB demonstrated |
| 4 | IOSurface notify callback `0xfffffff009c66018` → `0xfffffff009ca2200` | UAF (stale client in notify node) | **DoS-only** — six gates answered, none yields a controlled primitive |
| 5 | `csops`/`csops_audittoken` body `0xfffffff00a74b788` → `0xfffffff00a78ed88` | validation/lifetime rework | **cannot-determine** — large per-op validation insert; no attributable memory-safety fault |
| 6 | `rt_setgate` `0xfffffff00a4bf3f0` → `0xfffffff00a5004e0` | OOB-read validation fix | **not app-reachable** — gate is a root/entitled `PF_ROUTE` socket |

The diff pass itself: core kernel **283** changed pairs with added branch/guard
ops and **4** guard-constant-only functions; kexts **1,818** candidate rows of
which **334** carry an added unsigned bound across **45** kexts; the write-lens
indexed-store pass found **6** paired-changed and **22** new-in-B functions with
an indexed store, all of which reduce to known/pre-existing code on inspection
(§1, §2.10). No *newly-added bounds check* in either build protects an
app-reachable attacker-indexed store to a kernel object — the one clean new
bound found sits on a decompression path (rank 3).

---

## 1. Diff pass — method and real output

Counting rule: a pair counts as a code change only after
(a) `kernel_func_align` mnemonic-multiset pairing (a *stronger* filter than
masking: an immediate-only edit keeps the key and is not reported), and
(b) a full-function masked comparison in which every register operand is
blanked to `r` and every immediate/branch-target to `i`. My driver is
`~/.hermes/cache/scratch/mask_diff.py` (built on the lab's `disasm_all`);
it exists because `fn_norm_diff.py` truncates at the first `retab`, which
silently loses the delta for multi-return functions (verified on `csops`:
`fn_norm_diff` reported 31/31 insns and "skeleton equal" where the real
function is 875/895 insns).

### 1.1 Core kernel

```
$ ~/pwnenv/bin/python lab/kc/kernel_func_align.py --min-bound 1 \
      --json results/kernel_func_align_bounds_2026-11-25.json
...
[written results/kernel_func_align_bounds_2026-11-25.json]      # 283 rows
$ ~/pwnenv/bin/python lab/kc/kernel_bound_const.py \
      --json results/kernel_bound_const_2026-11-25.json
functions with a shared mnemonic key: 14658
shared-key functions whose guard-constant multiset differs: 4
```

All 283 structural rows were filtered for added guard mnemonics
(`cmp/tst/cbz/cbnz/tbz/tbnz/b.cond`): 283 carry at least one. The 4
const-only rows (invisible to any mnemonic diff — the classic silent bounds
fix shape) and their resolution:

| A → B | constants | resolution |
|---|---|---|
| `0xa5869f0` → `0xa5c89ac` | 258→284, 517→569 (and buffer 0x1028→0x11c8) | pktap-family **record growth**: the bound moved with the size parameter (`mov w20,#0x11c8`, `cmp x8,#0x11c`, `cmp x9,#0x239`). Not a tightening. |
| `0xa892468` → `0xa8d61c0` | 1088→1096 | `nx_netif_flow_add`: struct size 0x440→0x448 (flowstats grew by 8). |
| `0xa892ec0` → `0xa8d6c18` | 1088→1096 | `nx_netif_flow_remove`, same struct growth. |
| `0xa6a69e4` → `0xa71c64c` | −3592 (0xE08) | a comparison **removed** in B; cannot be a 27.2 fix for A. |

### 1.2 Kexts — guard-add scan and write lens

```
$ ~/pwnenv/bin/python lab/kc/kext_delta_scan.py \
      --json results/kext_delta_scan_a446_b119_2026-11-25.json
# JSON: 255 kexts, 1818 candidate rows; 334 rows in 45 kexts carry added_ub
# (computed from the JSON; top kexts: ANE 121, apfs 35, SEPCredentialManager 21,
#  sandbox 20, AVE2 13, RTBuddy 12, corecrypto 8, FSCompressionZlib 7,
#  DiskImages.UDIFDiskImage 6, IOHIDFamily 1)

$ ~/pwnenv/bin/python lab/kc/kext_idxstore_delta.py \
      --json results/kext_idxstore_delta_2026-11-25.json \
      --txt  results/kext_idxstore_delta_2026-11-25.txt
kexts scanned: 255  funcs(A+B): 313195  elapsed 402s
paired-changed functions with an INSERTED indexed store/guard: 6
new-in-B functions containing an indexed store: 22
```

The 6 paired-changed indexed-store rows and what their B-side store context
actually is (each inspected):

| kext | B store | finding |
|---|---|---|
| AppleH11ANEInterface | `strb wzr,[x19,x8]` | the known ANE fix (operator-excluded in prior work) |
| RTBuddy | `str q0,[x9,x8]` | `subs x10,x10,#0x10; b.ne` zero-fill loop — bounded |
| ApplePPMCPMS | `str w8,[x10,x9,lsl #2]` | power-management loop store; no app path |
| AppleT8110CLPC | `str x8,[x9,x22,lsl #3]` | clock/power loop store indexed by the same loop register it reloads; no app path |
| IOAudioCodecs | `strh w9,[x8,x19]` | audio-codec bitstream writer (shift/bit loops); no app path |
| com.apple.security.sandbox | `str x9,[x22,w8,uxtw #3]` | **pre-existing** counter-indexed store (§2.10); B adds only two log-call stubs, not a bound |

The 22 new-in-B rows are dominated by the FairPlayIOKit/ASIOKit
prologue-free regions (the known blind spot — new code, no A-side twin) and
small corecrypto/apfs/RTBuddy routines with fixed loop bounds.

### 1.3 The one clean new bound: decompression codec

`AppleFSCompressionTypeZlib` and `DiskImages.UDIFDiskImage` contain the *same*
changed functions byte-for-byte (same `nA/nB/ratio` per row — a shared codec
source compiled into two kexts). Seven functions in each carry newly-added
unsigned bounds. One was verified at instruction level on both builds:

A `0xfffffff0088ce1e8`–`0x88ce204` (match-copy block):
```
0xfffffff0088ce1e8:  ldrb     w16, [x16]
0xfffffff0088ce1ec:  strb     w16, [x15]
0xfffffff0088ce1f0:  lsr      x15, x13, #2
0xfffffff0088ce1f4:  add      x13, x11, x12
0xfffffff0088ce1f8:  add      x2, x14, x12
0xfffffff0088ce1fc:  sub      x11, x13, x19
0xfffffff0088ce200:  cmp      x11, x15
0xfffffff0088ce204:  b.lt     #0xfffffff0088ce058
```
B `0xfffffff0088fb64c`–`0x88fb674`:
```
0xfffffff0088fb64c:  ldrb     w16, [x16]
0xfffffff0088fb650:  strb     w16, [x15]
0xfffffff0088fb654:  mov      x0, #0
0xfffffff0088fb658:  lsr      x15, x13, #2
0xfffffff0088fb65c:  add      x13, x11, x12
0xfffffff0088fb660:  add      x2, x14, x12
0xfffffff0088fb664:  cmp      w9, w15          <-- new in B
0xfffffff0088fb668:  b.hi     #0xfffffff0088fb4bc   <-- new in B
0xfffffff0088fb66c:  sub      x11, x13, x19
0xfffffff0088fb670:  cmp      x11, x15
0xfffffff0088fb674:  b.lt     #0xfffffff0088fb4bc
```
`w9` is a 5-bit field materialised at `0x88fb604 ubfx x9,x10,#5,#5` and used
as the small-copy length (`cmp w9,#0x10` at `0x88fb690` selects the
8/4/2/1-byte cascade); `w15 = (u16 at [x2+1]) >> 2`. The added `cmp/b.hi`
therefore guards a field-derived copy length against a stream-derived length —
a real new bound on a copy path, not a regalloc artifact.

**Claim boundary vs the prior record.** STATUS 99/105 concluded the
27.0.1→27.2 change to this kext is "exactly ONE new check" (the
`ChunkCompression` under-production check at `0x8cf8f4`/`0x8fc284`) and that
"every other instruction block is identical modulo register allocation". That
conclusion was scoped to the ChunkCompression loop and log-string analysis.
Today's fresh, register+immediate-masked scan of the whole kext finds seven
changed functions with added unsigned bounds, one of which is the guard above.
The prior finding (destination copy bounded by `min(desc.len, remaining)`) is
not contradicted — this is a different function — but the "identical
elsewhere" wording should not be read as exhaustive.

---

## 2. Candidate analyses (both builds disassembled by hand)

### 2.1 `_fill_procworkqueue` — UAF (rank 1)

A `0xfffffff00a6fa200` (85 insns), B `0xfffffff00a73d66c` (200 insns):

```
; A — unlocked, unretained load then ~35 dereferences
0xa6fa210: ldr  x20, [x0, #0x638]      ; p->p_wqptr, plain load
0xa6fa214: add  x8, x20, #1
0xa6fa218: cmp  x8, #2
0xa6fa21c: b.hs 0xa6fa228              ; reject only {NULL,~0}
0xa6fa22c: add  x0, x20, #0x20
0xa6fa230: bl   0xa24f400              ; lck_ticket_lock_try(&wq->wq_lock)
0xa6fa234: cbz  w0, 0xa6fa344          ; EBUSY if not acquired
... load wq+0x80, +0x5a, +0x56, +0x58, +0x130.., write pwqinfo ...
0xa6fa334: add  x0, x20, #0x20
0xa6fa338: bl   0xa24f5a8              ; unlock
```
```
; B — proc lock + os_ref retain/release
0xa73d688: mrs  x20, tpidr_el1
0xa73d690: add  x10, x0, #0x58
0xa73d694: casa x8, x9, [x10]          ; proc lock
0xa73d6a0: ldr  x19, [x0, #0x638]      ; p_wqptr under the lock
0xa73d6a4: add  x8, x19, #1
0xa73d6a8: cmp  x8, #1
0xa73d6ac: b.hi 0xa73d6d0
0xa73d6d0: add  x8, x19, #0x38
0xa73d6d4: mov  w9, #1
0xa73d6d8: ldadd w9, w9, [x8]          ; os_ref_retain(wq->wq_refcnt)
0xa73d6dc: mov  w10, #-0xfffffff
0xa73d6e0: add  w9, w9, w10
0xa73d6e4: cmp  w9, w10
0xa73d6e8: b.ls 0xa73d89c              ; OS_REFCNT_MAX guard
...
0xa73d834: add  x0, x19, #0x38
0xa73d83c: ldadd w8(-1), w8, [x0]      ; os_ref_release
0xa73d844: cmp  w8, #1
0xa73d848: b.eq 0xa73d8e0              ; last ref -> destroy path
```

**Real bug?** Yes — instruction-level: A loads `p_wqptr` with no lock and no
retain, then dereferences ~35 fields and writes lock words. `workq_exit`
clears `p_wqptr` and drops the last reference; a reader that loaded before the
clear keeps using freed memory. B's lock+retain is exactly the fix.

### 2.2 `ptmx_kqops` — UAF (rank 2)

A detach `0xfffffff00a7a3c00` (full body verified):
```
0xa7a3c20: ldr   x16, [x22, #0x28]!   ; kn_hook (PAC-signed ptmx_ioctl*)
0xa7a3c44: autda x16, x9              ; authenticates *provenance only*
0xa7a3c48: ldr   x20, [x16]           ; pti->pt_tty  -- first deref of the hook
0xa7a3c4c: mov   x21, x16             ; x21 = pti
0xa7a3c50: bl    0xa79cb8c            ; tty_lock(tp)
0xa7a3c58: ldur  x8, [x22, #-0x10]    ; kn_selnext
0xa7a3c84: ldr   x9, [x21, x8]        ; pti->sel.si_note
0xa7a3ca4: str   x9, [x8, #0x18]      ; unlink via the hook's pti
0xa7a3cb0: str   x9, [x21, x8]
0xa7a3cb4: str   xzr, [x22]           ; kn_hook = NULL
0xa7a3cbc: bl    0xa79a490            ; tty_unlock
```
B detach `0xfffffff00a7e7590`:
```
0xa7e75b4: ldr  x16, [x22, #0x28]! ; hook = tty (refcounted), with cbz NULL check
0xa7e75f0: bl   0xa7e0274          ; tty_lock
0xa7e75f4: ldr  x16, [x22]         ; re-read hook
0xa7e7620: ldr  x8, [x20, #0x18]   ; kn_selnext
0xa7e7624: cmn  x8, #1
0xa7e7628: b.eq 0xa7e7720          ; autodetached -> pti := NULL
0xa7e7630: ldr  w9, [x16, #0xbc]   ; tp->t_dev
0xa7e7634: and  x23, x9, #0xffffff  ; minor
0xa7e7648: casa x8, x9, [x24]      ; global ptmx lock (0xae00178)
0xa7e7658: ldr  w8, [x8, #0x930]   ; pis_total
0xa7e765c: cmp  w23, w8
0xa7e7660: b.ge 0xa7e76bc          ; out of range -> pti = NULL
0xa7e7668: ldr  x8, [x8, #0x928]   ; table
0xa7e766c: ldr  x23, [x8, x23, lsl #3]
0xa7e7684: cbz  x23, 0xa7e7720     ; NULL -> skip unlink
```

**Real bug?** Yes — A stashes an unrefcounted `ptmx_ioctl *` that
`ptmx_free_ioctl` frees on last close; PAC proves the pointer was written by
this knote, not that the object is alive. B switches the hook to the retained
`tty *` and re-resolves the pti by minor under a bound-checked, NULL-checked
global lookup.

### 2.3 IOSurface notify callback — DoS-only (rank 4)

Both builds (A `0x9c66018`, B `0x9ca2200`) are the same function modulo
relocation: lock `client+0xd8`, call lookup `0x9c6599c` / `0x9ca1b84`, unlock,
enqueue `{w2,w3}` after. The lookup (verified on both, only relocated) has:

```
cmp w9, w1 ; b.ls -> 0          ; idx < count
ldr x8, [x0,#0x108]             ; array
add x10, x8, x9, lsl #3
subs x9, x10, x8 ; b.lo -> err  ; span = count*8 recomputed
lsr x10, x9, #0x20 ; cbnz -> err
lsl w10, w10, #3 ; add w11, w10, #8
cmp w11, w9 ; b.hi -> err       ; idx*8+8 <= span
ldr x16, [x17] ; cbz -> 0
movk x17, #0xf69b, lsl #48
autda x16, x17 ; xpacd ; cmp ; b.eq ; brk #0xc472
ldr x8, [x16,#0x10] ; ldr x9, [x0,#0x118] ; cmp ; b.ne -> err
```
Six gates (skill order): **1 reclaim** — `kalloc_type` per-callsite descriptor
`0x807a100` (alloc site `0x9c5f11c`: `adrp x0,#0x807a000; add #0x100;
mov w1,#0x148; bl 0x9c7003c`) — typed, no arbitrary reclaim; **2
linked-while-free** — the notify node is not freed by teardown, but the client
pointer at `node+0x58` stays stale after client destruction; **3 consumer
locking** — the walk holds the root lock `root+0x150` across the callback and
purge takes the same lock first; **4 bounds at use** — recomputed at the
dereference (`idx < count`, span `= count*8`, `idx*8+8 <= span`); **5 pointer
auth** — each entry `autda`-authenticated with slot|`0xf69b` then
`xpacd`+`brk #0xc472`; **6 what the write stores** — the client lock word
(per-CPU ticket value) and the `{w2,w3}` event args, both kernel-chosen, with
no attacker-chosen value or address.

### 2.4 `csops`/`csops_audittoken` (rank 5)

A `0xa74b788` (875 insns) vs B `0xa78ed88` (895 insns), masked similarity
0.724 with one 103-insn insert. The insert (B `0xa78f014`–`0xa78f1ac`)
is a per-op validation block: op-mask `1<<op & 0x74ca1` (ops
`{STATUS,CDHASH,ENTITLEMENTS_BLOB,BLOB,IDENTITY,TEAMID,DER_ENTITLEMENTS_BLOB,
VALIDATION_CATEGORY,CDHASH_WITH_INFO}` — the XNU "not restricted to root" list),
then a proc-lock-protected check on `[proc+0x18]` against `[x21]`/`[x21+8]`
range bounds, a table lookup (`lsr #0xa; and #~0xf; ldrh & 0x3ff == 5`), a
`[x1] == proc` back-pointer test, and a PAC'd `proc+0x538` deref; plus a
unified exit path that releases a reference (`cbnz x27; bl 0xa44caa8`).
Handlers are refactored across the function (many replaces).

This is consistent with 27.2 hardening/refactor of target-process handling,
not with a small added bound on an indexed access. No A-side memory-safety
fault is attributable from the binary alone → **cannot-determine**.

### 2.5 `rt_setgate` — OOB-read validation fix, root-only gate (rank 6)

A `0xa4bf3f0` (481) vs B `0xa5004e0` (498), similarity 0.915. A read the
route's sockaddr with only a length≥2 + pointer-overflow test:
```
0xa4bf22c: ldr  x0, [x8,#0x18]      ; sockaddr
0xa4bf234: ldrb w8, [x8,#0x14]      ; sdl_len
0xa4bf238: cmp  x8, #2 ; b.lo ...
0xa4bf240: add  x8, x0, x8
0xa4bf244: cmp  x0, x8 ; b.hi ...
0xa4bf24c: ldrb w8, [x0,#1]
```
B replaces this with an AF_LINK field validation that reads `[x23]` (sdl_len),
`[x23+2]` (nlen), `[x23+5]` (alen), logs
`%s: rejecting AF_LINK gateway on index %u with unusable link address (nlen %u, alen %u, sdl_len %u)`
and bails. Real validation fix on a struct-derived read; the gate is a
`PF_ROUTE` routing socket, which on iOS requires root/entitlement — no app
path.

### 2.6 `pktap`/`iptap` tap callbacks — downgraded (counter, not lifetime)

The skill warning "a refcount-shaped delta is not a refcount" applies exactly
here. Both builds contain the full `os_ref_retain`/`os_ref_release` shape on a
global counter (A `0xadad984`, lock `0xadf68c8`; B `0xadf1a64`, lock
`0xae3a8c8`), and the panic helpers resolve the semantics:

```
A 0xaa81074 string: "os_refcnt: unexpected release of final reference (rc=%p)"
A 0xaa810d4 string: "os_refcnt: underflow (rc=%p)"
```
i.e. release-to-zero is treated as a bug and panics — the counter is a
**live-count/statistics** refcount, not an object lifetime. The B delta adds a
second counter (`+0xae3a8e8`, incremented/decremented only in the 0x95/iptap
paths) and reorders; `iptap_tap_callback` A `0xa582484` → B `0xa5c4280`
(76→98 insns, similarity 0.851): inserts are the second counter and its
overflow check. No free path, no primitive. Downgraded from the prior
"lifetime-shaped" flag.

### 2.7 `if_ports_used_add_inpcb` / `_add_flow_entry` — downgraded

`0xa4dcad4` → `0xa51dd84` (253/277 insns; similarity 0.925) and
`0xa4dd620` → `0xa51e930` (252/276; 0.871). The inserted block replaces A's
scope-byte test
```
0xa4dcc10: ldrb w8,[sp,#0x40] ; cmp w8,#0xfe ; b.ne ...
0xa4dcc1c: ldrsb w8,[sp,#0x41] ; cmn w8,#0x41 ; b.gt ...
```
with
```
0xa51dfe0: ldrb w8,[sp,#0x41] ; and w9,w8,#0xf0 ; cmp w9,#0x30
0xa51dfec: and w9,w8,#0xf ; ccmp w9,#2,#0,#ne ; cset w8,eq
0xa51dff4: cmp w9,#1 ; b.eq ... ; cbz w8 ...
```
a stricter IPv6 scope-byte interpretation (high nibble 3, low nibble 1|2), not
a bound on an index. `"%s: ifindex %u too big"` **already exists in A and is
referenced by the same functions** (strrefs both builds), so the row is not a
new ifindex bound.

### 2.8 `necp_set_socket_resolver_signature_from_parameters` — mispair / new code

`kernel_func_align` reported A `0xa51f4f4` → B `0xa5608e0` with a 153-insn
"TLV bounds insert". Verification refutes the pairing:
- the string `necp_set_socket_resolver_signature_from_parameters` exists
  **only in B** (`strings -a`: absent from A);
- content re-pairing gives A `0xa51f4f4`'s best B twin as `0xa5614f8`
  (ratio 0.819) whose real delta is event-list refactoring (`bl 0xa78856c` /
  `0xa5617c8` / `0xa788838`), not TLV checks;
- B `0xa5608e0` is *new 27.2 code* (a TLV walk over `[client+0x5a0]` /
  `[client+0x5a8]` with length/overflow checks: `cmp x23,#5`,
  `cmp x8,x20; b.lo`, `sub x9,x23,x9; cmp x9,x28; b.lo`,
  `cmp w8,#0xcb; cset` …).
Both the reported row and the earlier "added TLV bounds" narrative are
alignment artifacts over new code; no A-side site is identified.

### 2.9 `in_multi_detach` / IGMP-MLD deferral

A **has** `in_multi_detach` (`0xa5c5da8`, string `"%s: inm=%p negative reqcnt
@%s:%d"`), so the B-side `in_multi_detach` insert (`0xa6083f4`) is a new
variant of already-present machinery, not a missing A function. The multicast
free path remains interface-detach-driven (prior lab result: not uid-501
triggerable).

### 2.10 `com.apple.security.sandbox` counter-indexed store — pre-existing

A `0x9fa9e44`: `ldaddal w20,w8,[x19]` (counter `0x80e7aa0`) then
`str x9,[x21,w8,uxtw #3]` (array `0x80e7aa8`); a second increment/store pair
follows. B `0x9fe5d40`–`0x9fe5d4c` has the identical shape at
`0x80f51c8`/`0x80f51d0`/`0x80f5310`. A's function performs **2** such stores (whole-function scan), the consumer mask is 16 bits, and the function has
**no direct `bl`/`b` caller in either build** (indirect dispatch only) — it is
the init-time hook-installer. B adds two 6-insn logging stubs, no bound.
Pre-existing, not a 27.2 fix; not a demonstrated primitive (2 entries per call
vs 16-slot consumer; no reachable repeat trigger).

### 2.11 `vm_object` paging and `in6_tmpifadd`

- `0xa2f1118` → `0xa33151c`: B inserts an increment + signed-wrap test + panic
  on a counter at `[obj+0xe8]`
  (`add x8,x8,#1; lsl x9,x8,#0x1f; str w8,[x19,#0xe8]; cmp x8,x9,asr #31; b.eq panic`)
  with the new log `vm_object_*_req_begin(%p): overflow`. A wrap-check added
  = hardening against counter wraparound (112576-family), not a controllable
  primitive → cannot-determine.
- `0xa6ca574` → `0xa70d518` (`in6_tmpifadd`): added attempt counter/loop and
  new error log ("failed to add address. err=%d"); address assignment is not
  app-triggerable → not promoted.

---

## 3. Six gates — UAF candidates

| Gate | `ptmx_kqops` (A `0xa7a3c00`) | `_fill_procworkqueue` (A `0xa6fa200`) | IOSurface notify (A `0x9c66018`) |
|---|---|---|---|
| 1 Reclaim | **CLOSED** — `ptmx_ioctl` from `kalloc_type` per-callsite desc `0xfffffff007c7bf70` (`adrp x0,#0x7c7b000; add #0xf70; mov w1,#0x8004; bl 0xa24541c`); same-type refill only, no controlled bytes | not localized (cannot-determine); the object is a `workqueue` whose fields the reader fills into a caller buffer | **CLOSED** — desc `0x807a100`, size 0x148 |
| 2 Linked-while-free | **OPEN** — nothing unlinks the knote when `ptmx_free_ioctl` frees the pti; the stale hook stays | pointer cleared by `xchg` before free, but a reader that loaded before the clear keeps a live register | node is not freed by teardown; stale `node+0x58` client pointer persists |
| 3 Consumer locking | **OPEN** — callbacks take `tty_lock(tp)`, *not* the global ptmx lock the freer uses | **OPEN** — `lck_ticket_lock_try(&wq->wq_lock)` does not serialize against `workq_deallocate` | **CLOSED** — walk holds `root+0x150`; purge takes it first |
| 4 Bounds at use | n/a (pointer deref) | n/a | **CLOSED** — `count*8` span recomputed and `idx*8+8 <= span` |
| 5 Pointer auth | does **not** close — `autda` authenticates the stale-but-validly-signed hook; PAC is not a liveness check | n/a (plain data pointer) | **CLOSED** — `autda`(slot\|0xf69b) + `xpacd` + `brk #0xc472` |
| 6 What the write stores | **FAILS** — writes are lock-word ticket values and list links (`str x9,[x21,x8]`), kernel-chosen, no attacker address/value | **FAILS** — writes are lock words at wq+0xa/0xc + stats copyout; no attacker address/value | **FAILS** — client lock word (per-CPU token) + `{w2,w3}` event args |

Consequence: all three are **DoS/corruption-shaped UAFs**, not controlled
read/write primitives. Gate 6 is the binding constraint in each; gates 1/3
additionally remove the reclaim/use paths for ptmx and IOSurface.

---

## 4. Reachability and device status

### 4.1 Exact userland gates

- **ptmx kqops**: `open("/dev/ptmx", O_RDWR|O_NOCTTY)` (or
  `posix_openpt`) + `kqueue()` + `EVFILT_READ|EVFILT_WRITE` on the master,
  then a close/kevent race. No entitlement, but the device node is the gate.
- **workqueue**: `proc_pidinfo(pid, PROC_PIDWORKQUEUEINFO=12, 0, buf, 16)` →
  `proc_pidworkqueueinfo` → `fill_procworkqueue`. `CHECK_SAME_USER`; the race
  needs a live **same-uid (501) peer** exiting/execing while another thread
  hammers its pidinfo. Self-query works; cross-process query is the gate.
- **IOSurface**: `IOSurfaceRootUserClient` external method (notify
  registration/purge), i.e. an `IOSurface` userclient handle — app-reachable,
  but all six gates above.
- **zlib codec**: a decmpfs-compressed file the app can read
  (`com.apple.decmpfs` xattr / compression API). Prior lab work proved this
  kext's decompression path is reachable from uid 501 on this device with a
  device-confirmed leak (STATUS 98/99), which is why rank 3 outranks the
  root-gated validation fixes despite the unproven A-side OOB.
- **rt_setgate**: `PF_ROUTE` socket (`RTM_ADD`/`RTM_CHANGE` AF_LINK gateway) —
  root/entitled; no app path on iOS.

### 4.2 Device session (MiPhone, 24A446) — BLOCKED, not forced

The device was in use by another job at session start (`flank_run.sh` +
`iproxy 2224`). By the time the static work was done it had dropped off USB
entirely; a fresh test was attempted and refused cleanly:

```
$ xcrun devicectl list devices
MiPhone  <DEVICE_UDID_14_6>  unavailable  iPhone SE (3rd generation)
Ab. B    <DEVICE_UDID_ALT>  unavailable  iPhone SE (3rd generation)
$ ideviceinfo -u <DEVICE_UDID_14_6>
ERROR: Device <DEVICE_UDID_14_6> not found!
$ ~/pwnenv/bin/python -m lab.spby_remote --host 127.0.0.1 run "uname"
kex_exchange_identification: read: Connection reset by peer
$ system_profiler SPUSBDataType | grep -i iPhone      # (no output)
```

Tunnel-up-but-reset means no helper listener; lockdown says "not found" —
the phone is not reachable for a fresh gate test this session. No reboot, no
reinstall, no forced relaunch was attempted.

Prior device receipts on the same device/build (real helper output, quoted
from `results/ptmxrace_recheck_2026-11-23.md` and
`results/wdqrace_recheck_2026-11-21.md`):

```
ptmxrace 30 4 close
mode=close slots=4 scanners=4
run: joined (30s cap)
ptys ok=0 master_fail=411384 slave_fail=0 reg_fail=0
closes=0 scans=0 zero=0 err=0
survived=yes  (no kernel abort observed this run)
```
→ `/dev/ptmx` gate **closed for the uid-501 container**: zero ptys, zero
knodes, race never entered.

```
wdqrace 10 4 1
spawned=0 reaped=0 calls=0 ok=0 ebusy=0 esrch=0 eperm=0
other=[:] spawnErr=[1: 57050]
observed max nthreads=0 run=0 blocked=0 states=[:]
uid=501 survived=yes
wdqscan 128
ok=0 esrch=0 errnoHist=[:] short=[0: 128]
okPids=[] epermPids=[]
self=ok(nthreads=7 run=2 blocked=0 state=0) uid=501
```
→ self `PROC_PIDWORKQUEUEINFO` works; foreign-pid records: 0/128 (all pids
1…128 are root daemons), and `posix_spawn` is `EPERM` (57050) in this
container, so the two-process race was never exercised.

---

## 5. Negative-result discipline

- Every sweep ran fresh in this session (no inherited "0 findings"): the core
  align (283), the const pass (4/14658), the kext guard scan (1818/334/45) and
  the kext indexed-store pass (6/22) all printed their denominators.
- The two false-zero traps checked: tools were run from the repo root; the
  `--all`/`--cap` modes were used where `retab` truncation would hide a delta
  (`csops`, zlib); and zlib rows were re-paired by content after the first
  address-order pair proved a mispair (`necp`).
- `kext_idxstore_delta`'s 0.99-similarity sandbox row was *not* accepted as a
  fix: its store exists in both builds and the B inserts are logging stubs.
- The pktap "refcount" row was resolved by the panic strings, not by the
  instruction shape ("unexpected release of final reference" ⇒ live count).
- Where a row could not be attributed to a memory-safety effect, the verdict
  is `cannot-determine`, not "hardened".

## 6. Reproduction

```
# core-kernel bounds pass
~/pwnenv/bin/python lab/kc/kernel_func_align.py --min-bound 1 \
    --json results/kernel_func_align_bounds_2026-11-25.json
~/pwnenv/bin/python lab/kc/kernel_bound_const.py \
    --json results/kernel_bound_const_2026-11-25.json
# kext guard pass + write lens
~/pwnenv/bin/python lab/kc/kext_delta_scan.py \
    --json results/kext_delta_scan_a446_b119_2026-11-25.json
~/pwnenv/bin/python lab/kc/kext_idxstore_delta.py \
    --json results/kext_idxstore_delta_2026-11-25.json \
    --txt  results/kext_idxstore_delta_2026-11-25.txt
# both-build candidate reads
~/pwnenv/bin/python lab/kc/dis_va.py lab/kc/kernel-24A446.decompressed 0xfffffff00a6fa200 85
~/pwnenv/bin/python lab/kc/dis_va.py lab/kc/kernel-24B119.decompressed 0xfffffff00a73d66c 120
~/pwnenv/bin/python lab/kc/dis_va.py lab/kc/kernel-24A446.decompressed 0xfffffff00a7a3c00 64
~/pwnenv/bin/python lab/kc/dis_va.py lab/kc/kernel-24B119.decompressed 0xfffffff00a7e7590 132
~/pwnenv/bin/python lab/kc/func_dump.py   lab/kc/kernel-24A446.decompressed 0xfffffff009c66018
~/pwnenv/bin/python lab/kc/dis_va.py lab/kc/kernel-24B119.decompressed 0xfffffff009ca2200 44
~/pwnenv/bin/python lab/kc/dis_va.py lab/kc/kernel-24A446.decompressed 0xfffffff0088ce1c0 40
~/pwnenv/bin/python lab/kc/dis_va.py lab/kc/kernel-24B119.decompressed 0xfffffff0088fb600 44
# masked full-function diff (registers + immediates blanked)
~/pwnenv/bin/python ~/.hermes/cache/scratch/mask_diff.py \
    lab/kc/kernel-24A446.decompressed <A-va> lab/kc/kernel-24B119.decompressed <B-va> [--all]
```

Artifacts written by this session: `results/kernel_func_align_bounds_2026-11-25.json`,
`results/kernel_bound_const_2026-11-25.json`,
`results/kext_delta_scan_a446_b119_2026-11-25.json`,
`results/kext_idxstore_delta_2026-11-25.{json,txt}`. No device state was
modified; no file outside `results/` was touched except the scratch mask-diff
driver under `~/.hermes/cache/scratch/`.
