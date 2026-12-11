# kqops / workqueue lifetime audit — tty_ptmx kqops and fill_procworkqueue

**Date:** 2026-11-24
**Question:** do the two app-facing lifetime candidates that the 27.2 delta exposes
(`tty_ptmx` kqops, `fill_procworkqueue`/`workq_exit`) constitute genuine reachable
lifetime bugs on iOS 27.0.1 (24A446), and what did iOS 27.2 (24B119) change?
**Scope:** static, instruction-level audit of both kernels; no device run, no file
outside this report touched.
**Builds:** A = 24A446 (`lab/kc/kernel-24A446.decompressed`), B = 24B119
(`lab/kc/kernel-24B119.decompressed`). Cross-reference: host macOS 27.2.1
(`/System/Library/Kernels/kernel.release.t8142`, build 26B131, exported symbols) and
the local XNU source tree `~/sptm-resources/lab/tmp_work/xnu-12377.121.6` (macOS 26-era,
used only as a semantic reference; the 13432/27.x source is not available here).

**Grades.** **[O]** observed in the binaries; **[O-src]** observed in the nearest
available XNU source; **[O-dev]** observed in the lab's existing device receipts;
**[I]** inferred; **[U]** unverified. KRW is not claimed anywhere.

---

## 0. Bottom line

| Site | 27.2 fix, in one line | Genuine pre-fix lifetime bug? | Reachable from an unprivileged uid-501 app? | Verdict |
|---|---|---|---|---|
| `tty_ptmx` kqops | Knote hook changes from a raw PAC-signed `ptmx_ioctl *` to the retained `tty *`; every kqops callback re-resolves the `ptmx_ioctl` by minor through a ticket/mutex-protected global pointer table with a bounds check and NULL check | **Yes** — pre-fix callbacks dereference a stashed, unrefcounted `ptmx_ioctl` that `ptmx_free_ioctl()` frees on last close | **Not demonstrated.** The only userland trigger is `open("/dev/ptmx")` + EVFILT registration; the single device attempt could not open the master at all (0/411,384). Kernel path is real but the app-layer gate stayed shut in the tested container | **cannot-determine** (real bug; app gate unproven; DoS/corruption-shaped, no controlled write) |
| `fill_procworkqueue` | Adds a per-proc lock around the `p->p_wqptr` load and an `os_ref_retain`/`os_ref_release` pair on the workqueue (`wq+0x38`) with the `OS_REFCNT_MAX_COUNT` guard; last release runs the workqueue destroy path | **Yes** — pre-fix code loads `p_wqptr` unlocked and unretained, then try-locks and reads the workqueue across ~40 dereferences (including lock-word writes) | **Not demonstrated.** `proc_pidinfo(PROC_PIDWORKQUEUEINFO)` on self works on device, but the intended oracle never ran (child spawn EPERM) and the free-racer (target process exit/exec concurrent with an external fill) is unproven | **cannot-determine** (real bug; syscall reachable at least for self; race window unexercised) |

Neither site yields a controlled kernel read/write primitive from the instructions
present. Both are classic use-after-free shapes whose worst case is kernel memory
corruption *of the freed object itself* (lock words, list links, refcount fields),
i.e. panic/DoS or allocator-state corruption, not an attacker-chosen address/value.

---

## 1. `tty_ptmx` kqops (CVE-2026-84495 / 112474 row A4)

### 1.1 Where it lives and what the delta row actually is

The whole kqops cluster is in `com.apple.kernel/__TEXT_EXEC`, `tty_ptmx.c` (panic
strings resolve `@tty_ptmx.c`; the detach panic line moved 866 → 880 between builds,
+14 source lines). A/B function mapping (boundaries from `LC_FUNCTION_STARTS`):

| Function | A 24A446 | insns | B 24B119 | insns |
|---|---|---|---|---|
| `_ptmx_kqops_process` | `0xfffffff00a7a38a0` | 48 | `0xfffffff00a7e6f9c` | 92 |
| `_ptmx_kqops_common` | `0xfffffff00a7a3960` | 90 | `0xfffffff00a7e710c` | 91 |
| `_ptmx_kqops_touch` | `0xfffffff00a7a3ac8` | 52 | `0xfffffff00a7e7278` | 96 |
| `_ptmx_kqops_event` | `0xfffffff00a7a3b98` | 26 | `0xfffffff00a7e73f8` | 102 |
| `_ptmx_kqops_detach` | `0xfffffff00a7a3c00` | 64 | `0xfffffff00a7e7590` | 132 |
| `ptmx_kqfilter` (attach) | `0xfffffff00a7a4984` | 138 | `0xfffffff00a7e8424` | 142 |

The review's row A4 (`ios_a 0xfffffff00a7a3c00`, `tty_ptmx.c`, klass lifetime,
sim 0.612, delta `+ldr+11,mov+9,adrp+6,cmp+6 / -ldur`) is the **detach** function
(A `0xa7a3c00`). [O] The `-ldur` is literally the removed pre-fix hook load
(`ldur x8,[x22,#-0x10]` at A `0xa7a3c58`; B uses a plain `ldr x8,[x20,#0x18]` at
`0xa7e7620`). [O]

### 1.2 The object model

* `struct ptmx_ioctl` — the per-pty object: `pt_tty` at `+0x0`, `pt_flags` at `+0x8`
  (A common reads it as `ldr w8,[x2,#8]`; B reads a 16-bit field at `+0xa`, so the
  struct was also reshaped), `pt_selr.si_note` / `pt_selw.si_note` at `+0x38`/`+0x70`.
  Allocated by `ptmx_get_ioctl()` (`kalloc_type`), freed by `ptmx_free_ioctl()` after
  the **last** close of the master+slave pair: the global slot is set to NULL under
  the lock, then `ttyfree(pti->pt_tty); kfree_type(struct ptmx_ioctl, pti);`. [O-src,
  source lines `tty_ptmx.c:269-450` of the 12377 tree; the free side itself was not
  disassembled in A — **[I]** for exact A instruction form]
* `struct tty` — the pty's tty; `t_dev` (dev_t, minor = `dev & 0xffffff`) at `+0xbc`,
  `t_state` at `+0xc0`, `t_refcnt` at `+0x1e0`, embedded lock word at `+0x8`, lock
  owner at `+0x1e8`. A tty is held by the knote (`ttyhold`, `+0x1e0`) at attach and
  dropped at detach (`ttyfree`). [O] (offsets fixed by code: `ldr w10,[x3,#0xc0]` =
  `t_state & (TS_CONNECTED|TS_ZOMBIE)` = `0x120000` checks at `0xa7a39f4`; `t_dev`
  is the only 4-byte field immediately before `t_state`, so B's `ldr w9,[tp,#0xbc];
  and #0xffffff` at `0xa7e7494` is `minor(tp->t_dev)`.)
* `struct knote` — `kn_link` at `+0x10`, `kn_selnext` at `+0x18`
  (`KNOTE_IS_AUTODETACHED(kn)` = `kn_selnext.sle_next == (knote*)-1`, which is exactly
  the `ldr x8,[kn,#0x18]; cmn x8,#1; b.eq` tests in both builds), `kn_hook` at
  `+0x28` ("manually PAC-ed"), `kn_filtid` at `+0x40`, `kn_flags` at `+0x42`. [O-src
  `bsd/sys/event_private.h` + matching offsets in both disassemblies]
* Global ptmx state: A = lock `0xfffffff00adbc0b8`, table `0xfffffff00adfc848`,
  count `0xfffffff00adfc850`; B = lock `0xfffffff00ae00178`, table
  `0xfffffff00ae40928`, count `0xfffffff00ae40930`. The lock is an `lck_mtx`-shaped
  cas-ticket (see §1.6). [O]

### 1.3 Pre-fix (A): the knote hook is a raw, unrefcounted `ptmx_ioctl *`

`ptmx_kqfilter`/attach (`0xa7a4984`) looks the `ptmx_ioctl` up in the global table
(content identical to the fixed build) and then stores **the pti itself** in the
PAC-signed knote hook:

```
0xa7a4a3c: ldr  x20, [x19]              ; tp = pti->pt_tty
0xa7a4a40: bl   tty_lock(tp)            ; 0xa79cb8c: os_ref_retain(tp) + ticket lock
0xa7a4a50: add  x8, x20, #0x1e0
0xa7a4a58: ldadd w9(1), w9, [x8]        ; ttyhold(tp) with OS_REFCNT_MAX guard
0xa7a4a94: mov  x17, x19                ; x17 = pti            <-- the stashed object
0xa7a4a98: pacda x17, x16               ; sign with modifier derived from kn+0x28 / kn_filtid
0xa7a4a9c: str  x17, [x22, #0x28]       ; kn->kn_hook = pti
0xa7a4afc: ldr  x9, [x19, x8]           ; KNOTE_ATTACH to pti->pt_selr / pt_selw (kn+0x18 link)
0xa7a4b00: str  x9, [x0, #0x18]
0xa7a4b04: str  x0, [x19, x8]
```

Every kqops callback then reads that hook, `autda`s it and dereferences it with **no
liveness check at all**. PAC authentication proves only "this pointer was written by
this knote"; it says nothing about the object still existing.

`ptmx_kqops_event` (A `0xa7a3b98`, complete):

```
bti c
mov  x17, x0
ldr  x16, [x17, #0x28]!          ; kn_hook (PAC-signed pti)
cbz  x16, 0xa7a3be0
ldrsb x8,[x0,#0x40] ; ldrb w9,[x0,#0x41] ; ... eor #0x4f71
bfi  x17, x8, #0x30, #0x10
autda x16, x17                   ; x16 = ptmx_ioctl *  (NOT revalidated)
tbnz w1, #6, 0xa7a3be8           ; NOTE_REVOKE -> kn_flags |= EV_EOF|EV_ONESHOT (0x8010) ; ret 1
ldr  x3, [x8=x16]                ; x3 = pti->pt_tty        <-- first deref of the stashed pti
mov  x1, #0 ; mov x2, x16
b    ptmx_kqops_common           ; common(kn, NULL, pti, tp)
```

`touch` (`0xa7a3ac8`) and `process` (`0xa7a38a0`) are the same shape: hook → `autda`
→ `ldr x21,[x16]` (tp) → `bl tty_lock` (`0xa79cb8c`) → `bl common(kn, kev|NULL, pti=hook,
tp)` → `bl tty_unlock` (`0xa79a490`). `detach` (`0xa7a3c00`) additionally unlinks the
knote from `pti->pt_selr/pt_selw` **using the hook's pti**:

```
0xa7a3c48: ldr  x20, [x16]          ; tp = pti->pt_tty
0xa7a3c4c: mov  x21, x16            ; x21 = pti
0xa7a3c50: bl   tty_lock(tp)
0xa7a3c58: ldur x8, [x22, #-0x10]   ; kn_selnext  (AUTODETACHED test)
0xa7a3c84: ldr  x9, [x21, x8]       ; head = pti->sel.si_note      (x8=0x38|0x70 from filtid)
0xa7a3c90: ... walk kn_link, then
0xa7a3ca4/0xa7a3cb0: str x9, [x8,#0x18] / str x9, [x21,x8]   ; unlink writes into pti
0xa7a3cb4: str  xzr, [x22]          ; kn_hook = NULL
0xa7a3cbc: bl   tty_unlock(tp)
0xa7a3cd8: b    ttyfree(tp)
```

**What happens before the fix when the pti is gone:** `ptmx_free_ioctl()` (the last
close of the pty pair) sets the global slot to NULL and `kfree_type()`s the
`ptmx_ioctl`; the knote's hook still holds the signed pointer and the knote still
holds only the *tty*, never the pti. Any kqops call that resolves the hook after the
free (a detach racing the free, or `kevent` touch/process / selwakeup event delivery
racing it) dereferences the freed object: `[pti+0]` becomes a garbage "tty" pointer
that is then locked (`tty_lock` writes a ticket word and owner into `[tp+8]` /
`[tp+0x1e8]` and an `ldadd` at `[tp+0x1e0]`), `pt_flags`/`pt_send` are read from the
freed slab, and detach writes list pointers into `[pti+0x38]`/`[pti+0x70]`-relative
freed memory. That is a UAF with constrained writes, not a controlled primitive. [O
for the kqops side; I for the exact free interleaving]

### 1.4 Post-fix (B): hook holds the tty; every callback re-resolves the pti by id

The fixed attach stores **tp**, not pti (`0xa7e8424`):

```
0xa7e84dc: ldr  x20, [x19]              ; tp = pti->pt_tty  (x19 = table[minor])
0xa7e84e0: bl   tty_lock(tp)            ; 0xa7e0274
0xa7e84f0: add  x8, x20, #0x1e0
0xa7e84f8: ldadd w9(1), w9, [x8]        ; ttyhold(tp) with OS_REFCNT_MAX guard
0xa7e8510: add  x9, x22, #0x28
0xa7e8538: mov  x17, x20                ; x17 = tp             <-- the stashed object
0xa7e853c: pacda x17, x16
0xa7e8588: str  x17, [x9]               ; kn->kn_hook = tty
0xa7e85ac: ldr  x9, [x19, x8]           ; KNOTE_ATTACH still uses the looked-up pti
0xa7e85b0: str  x9, [x0, #0x18] ; str x0, [x19, x8]
```

Each of the four callbacks now does the same five-step sequence (process `0xa7e6f9c`,
touch `0xa7e7278`, event `0xa7e73f8`, detach `0xa7e7590`):

1. Read the hook, `autda` → **tp** (a tty that is refcounted: attach hold + the
   `tty_lock` performs a hold for the duration of the call).
2. `bl 0xa7e0274` = `tty_lock(tp)` (retain with saturation guard + ticket lock).
3. `cmn [kn+0x18],#1` → if the knote is autodetached, skip the lookup (pti := NULL).
4. Derive **`minor = tp->t_dev & 0xffffff`**, then, under the global `lck_mtx`:

```
0xa7e7494: ldr  w9, [x16, #0xbc]        ; tp->t_dev
0xa7e7498: and  x22, x9, #0xffffff      ; minor
0xa7e74a0: ldr  w9, [x20, #0x4e8]       ; my ticket
0xa7e74a4: adrp x21, #0xfffffff00ae00000 ; add #0x178  -> global lock
0xa7e74ac: casa x8(0), x9, [x21]        ; lock (contended -> 0xa28a2d4)
0xa7e74b8: adrp x8, #0xfffffff00ae40000 ; ldr w8, [x8, #0x930]   ; pis_total
0xa7e74c0: cmp  w22, w8
0xa7e74c4: b.ge 0xa7e7508               ; out of range -> pti = NULL
0xa7e74c8: adrp x8, #0xfffffff00ae40000 ; ldr x8, [x8, #0x928]   ; pis_ioctl_list
0xa7e74d0: ldr  x2, [x8, x22, lsl #3]   ; pti = table[minor]
0xa7e7514: casl w8, wzr, [x21]          ; unlock (retry -> 0xa28ae08)
0xa7e7520: mov  x1, #0 ; mov x3, x19    ; x3 = tp
0xa7e753c: b    ptmx_kqops_common       ; common(kn, kev|NULL, pti, tp)
```

5. `bl 0xa7ddb78` = `tty_unlock(tp)`; detach additionally `b 0xa7e03d0` = `ttyfree(tp)`.

The looked-up pti is then used for all pti-relative work and **NULL is handled**:
detach skips the `pt_selr/pt_selw` unlink when the lookup is NULL/out of range
(`cbz x23 -> 0xa7e7720` at `0xa7e7684`); `ptmx_kqops_common` gains a `cbz x2` guard
before reading `pt_flags` (B `0xa7e7170`; A had `ldr w8,[x2,#8]` unconditionally at
`0xa7a39c4`). [O]

So the fix adds, per callback: an id derived from the retained tty's `t_dev`, a
**bounds-checked (`cmp minor, pis_total; b.ge`) NULL-checked (`cbz`) table load
under the global lock**, and the switch of the knote hook from the unrefcounted
`ptmx_ioctl *` to the refcounted `tty *`. The `ptmx_ioctl` lifetime is no longer
coupled to the knote's lifetime at all: if it is missing/freed, the lookup returns
NULL and the callback degrades safely. [O/I]

### 1.5 Correction to the review's wording (A4)

* "B adds a bounds-checked global id→object lookup (5 sibling sites …)": **precise
  count is 4 new sites** (`process`, `touch`, `event`, `detach`). The identical
  lookup idiom already exists in **both** builds inside `ptmx_kqfilter`/attach
  (A `0xa7a4984`, B `0xa7e8424`), so 5 functions in B carry it, but only 4 are new.
  [O]
* "lck_mtx global and a pointer table": **correct** [O] — the lock is the
  `casa`-ticket `lck_mtx` family (identical first 8 instructions to macOS 27.2.1
  `_lck_mtx_lock` at `0xfffffe00073c91e4`), not an `lck_ticket`.
* The essential half the review's row text omits is the **knote-hook type change**
  (`pti` → `tty`); without it the added lookup would still leave `[pti]` derefs.

### 1.6 Cross-check against same-train macOS 27.2.1 symbols [O]

The host kernel (`kernel.release.t8142`, macOS 27.2.1 = same 27.2 source train as
24B119) exports exactly the helpers the iOS B code inlines:

* `_tty_lock` `0xfffffe00079e5c24` — `ldadd #1` on `[tty+0x1e0]`, `mov w10,#-0xfffffff;
  add; cmp; b.ls` → panic, then `casa` on `[tty+8]`, owner `[tty+0x1e8]`. This is
  byte-for-byte the shape of iOS B `0xa7e0274` (and iOS A `0xa79cb8c`).
* `_tty_unlock` `0xfffffe00079e3424` — clear owner, `casl` unlock, `ldaddl #-1` with
  panic-on-zero and free-on-last. Identical to iOS B `0xa7ddb78`.
* `_ttyfree` `0xfffffe00079e5d94` — `ldaddl #-1`, `== 1` → `clfree` the three queues,
  `lck_mtx_destroy`, `kfree`. Identical to iOS B `0xa7e03d0`.
* `_lck_ticket_lock` `0xfffffe00073d0048` — `mov #0x1000000; ldadda; ubfx #0x10,#8;
  cmp …,lsr #24; b.ne slowpath` — the exact fast path inlined at B `0xa73d718`
  (workqueue site, §2), i.e. `ldadda #0x1000000` is a **ticket-lock acquire**, not a
  refcount saturation counter.
* `_os_ref_retain_internal` `0xfffffe0007b69190` — `ldadd #1` + `-0xfffffff` guard →
  `os_ref_panic_retain`. `OS_REFCNT_MAX_COUNT = 0x0FFFFFFF` confirmed at
  `libkern/os/refcnt.c:16`.

### 1.7 Reachability from an unprivileged uid-501 app

**The userland trigger is exactly `open("/dev/ptmx")` + kqueue registration.** The
only way to reach `ptmx_kqfilter` is an fd whose `cdevsw->d_open == ptcopen` (the
attach checks this at `0xa7a49b4`/`0xa7e8454`), and `EVFILT_READ|EVFILT_WRITE`
registration on that fd is what calls it; the race itself is a close/kevent
collision on the same pty pair. Without a ptmx fd there is no knote and no path.

Device evidence [O-dev] (`results/ptmxrace_recheck_2026-11-23.md`, uid-501 helper,
24A446): `ptmxrace 30 4 close` → `ptys ok=0 master_fail=411384 slave_fail=0
reg_fail=0 closes=0 scans=0 zero=0 err=0 survived=yes`. **Every one of 411,384
master-open attempts failed**, so no pty, no knote, and the kernel race was never
exercised. That is a clean app-layer negative for the tested container, not a
negative for the kernel logic.

**Judgment.** The kernel-side lifetime fault is real and fix-revealed [O]. App-facing
reachability is **not established**: in the only container tested, the `/dev/ptmx`
gate was shut before the vulnerable path was even entered. If a process can obtain a
ptmx fd (entitled/system context, or a device profile where the sandbox permits
ptys), the race is live and would be DoS/corruption-shaped; no evidence supports
"reachable-and-corruptible with attacker control", and none of the observed writes
carry attacker-chosen values or addresses. Hence **cannot-determine** (Do not
promote to "reachable" without a successful ptmx open in an unprivileged context.)

### 1.8 Proposed minimal on-device probe (tty)

1. `posix_openpt(O_RDWR|O_NOCTTY)` (or `open("/dev/ptmx", O_RDWR|O_NOCTTY)`); **log
   errno per attempt first** — this is the gate; stop if it never succeeds.
2. On success: `grantpt`, `unlockpt`, `open(ptsname(m), O_RDWR|O_NOCTTY)` (slave).
3. `kq = kqueue()`; add `EVFILT_READ` (and a second fd/`EVFILT_WRITE`) with
   `EV_ADD` on the master fd (`kevent(kq, &ch, 1, NULL, 0, NULL)`).
4. Race, repeated for fresh ptys: thread A `close(master)`; thread B `close(slave)`;
   thread C hammering `kevent(kq, NULL, 0, evs, N, &{0,0})`. Variant: `dup()` the
   master so the knote outlives one close and the detach/free ordering shifts.
5. Oracle: kernel panic whose backtrace names the tty_ptmx kqops (or the
   `invalid knote %p detach, filter: %d @tty_ptmx.c` panic at line 880 in 27.2 /
   866 in 27.0.1, or a data abort at a pti-derived address).
6. Bounded (10^3–10^4 ptys), no heap grooming/spray — the probe establishes
   reachability of the fault, not exploitation.

---

## 2. `fill_procworkqueue` / `workq_exit` (row A5)

### 2.1 The changed site

`_fill_procworkqueue`: **A `0xfffffff00a6fa200` (85 insns) → B `0xfffffff00a73d66c`
(200 insns)**. Source semantics [O-src]: called from `proc_pidworkqueueinfo()` for
`proc_pidinfo(PROC_PIDWORKQUEUEINFO)` (`proc_info.c:1529`) and from the exit path
(`kern_exit.c:702`); it returns the workqueue's thread/run/blocked/state counters.

Object: **`struct workqueue`**, reached as `proc->p_wqptr` at `proc+0x638`. Layout
anchors observed in B: `wq_lock` (`lck_ticket_t`) at `+0x20` (word at `+0x28`, owner
`+0x2c`), `wq_thread_call_last_run` at `+0x30`, `wq_refcnt` at `+0x38` — consistent
with `bsd/pthread/workqueue_internal.h` (`wq_delayed_call`, `wq_immediate_call`,
`wq_death_call`, union at `+0x18`, `lck_ticket_t wq_lock`, `uint64_t
wq_thread_call_last_run`, `struct os_refcnt wq_refcnt`). [O/I]

### 2.2 Pre-fix (A): unlocked, unretained load, then use

```
0xa6fa210: ldr  x20, [x0, #0x638]        ; p->p_wqptr   (plain load, NO proc lock, NO retain)
0xa6fa214: add  x8, x20, #1
0xa6fa218: cmp  x8, #2
0xa6fa21c: b.hs 0xa6fa228                ; proceed unless wqptr is {NULL, ~0} (WQPTR_IS_INITING)
0xa6fa220: mov  w0, #0x16 ; b 0xa6fa348  ; EINVAL
0xa6fa22c: add  x0, x20, #0x20
0xa6fa230: bl   0xa24f400                ; lck_ticket_lock_try(&wq->wq_lock); returns bool
0xa6fa234: cbz  w0, 0xa6fa344            ; if not acquired -> w0=0x10 EBUSY
0xa6fa238..0xa6fa32c:                    ; ~35 loads from wq (+0x80.., +0x56/+0x58/+0x5a,
                                         ; +0x130..+0x136, +0x138..+0x188), writes pwqinfo
0xa6fa334: add  x0, x20, #0x20
0xa6fa338: bl   0xa24f5a8                ; lck_ticket_unlock(&wq->wq_lock)
0xa6fa33c: mov  w0, #0 ; ret
```

`0xa24f400` is the out-of-line `lck_ticket_lock_try` shape (`casah` loop on lock+0xa,
owner store lock+0xc, returns `cset eq`); `0xa24f5a8` is `lck_ticket_unlock` (`str
wzr,[lock+0xc]`, bump `[lock+0xa]`). [O]

**What happens before the fix when the workqueue is gone:** the freer is
`workq_exit()` [O-src]: `wq = os_atomic_xchg(&p->p_wqptr, NULL, relaxed); if (wq)
{ …cancel/free thread calls, drain lists…; workq_deallocate(wq); }`, and
`workq_deallocate()` is `if (os_ref_release_relaxed(&wq->wq_refcnt) == 0)
workq_deallocate_queue_invoke(...)` (destroy via the mpsc daemon). A
`fill_procworkqueue()` that loaded the non-NULL `p_wqptr` just before the xchg keeps
dereferencing the workqueue: it try-locks `wq->wq_lock` (CAS **writes** into
`wq+0xa`/`wq+0xc`), reads ~35 fields, and unlocks (more writes) — all against freed
(or freed-and-reused) memory once the last ref drops and the destroy runs. If the
pointer is cleared before the load, the `{NULL,~0}` check returns EINVAL safely; the
bug is the load-then-free interleaving, not the missing-pointer case. [O for A/B
instructions; I for the interleaving]

### 2.3 Post-fix (B): proc lock + os_ref retain/release around the load

```
0xa73d688: mrs  x20, tpidr_el1
0xa73d690: add  x10, x0, #0x58
0xa73d694: casa x8(0), x9(ticket), [x10]    ; proc lock (lck_mtx-shaped; contended -> 0xa28a2d4)
0xa73d6a0: ldr  x19, [x0, #0x638]           ; p_wqptr, now read under the proc lock
0xa73d6a4: add  x8, x19, #1
0xa73d6a8: cmp  x8, #1
0xa73d6ac: b.hi 0xa73d6d0                   ; proceed unless {NULL, ~0}
0xa73d6d0: add  x8, x19, #0x38
0xa73d6d4: mov  w9, #1
0xa73d6d8: ldadd w9, w9, [x8]               ; os_ref_retain(wq->wq_refcnt)
0xa73d6dc: mov  w10, #-0xfffffff            ; OS_REFCNT_MAX_COUNT = 0x0FFFFFFF
0xa73d6e0: add  w9, w9, w10
0xa73d6e4: cmp  w9, w10
0xa73d6e8: b.ls 0xa73d89c                   ; else bl 0xaac5ed0 (os_ref_panic_retain shape)
0xa73d6ec: ... casl unlock proc lock          ; retry -> 0xa28ae08
0xa73d710: add  x8, x19, #0x28
0xa73d714: mov  w9, #0x1000000
0xa73d718: ldadda w9, w8, [x8]              ; lck_ticket_lock(&wq->wq_lock) fast path
0xa73d71c: ubfx w9, w8, #0x10, #8
0xa73d720: cmp  w9, w8, lsr #24
0xa73d724: b.ne 0xa73d8bc                   ; contended -> bl 0xa28f5a8 (lck_ticket slowpath)
0xa73d72c: str  w8, [x19, #0x2c]            ; lock owner/ticket
0xa73d730..0xa73d828:                      ; same stats loads as A, writes pwqinfo
0xa73d830: bl   0xa28f850                   ; lck_ticket_unlock(&wq->wq_lock)
0xa73d834: add  x0, x19, #0x38
0xa73d83c: ldadd w8(-1), w8, [x0]           ; os_ref_release(wq->wq_refcnt)
0xa73d840: cbz  w8, 0xa73d8dc               ; bl 0xaac5ea0 (release-of-final panic shape)
0xa73d844: cmp  w8, #1
0xa73d848: b.eq 0xa73d8e0                   ; last ref -> inline workqueue destroy path
```

The `== 1` tail (`0xa73d8e0`):
mpsc destroy-link unlink on `wq+0x18`, then `bl 0xa2ea46c`, `bl 0xa2ebc08`, `bl
0xa2e9dac`, a `wq+0x20` flags check against `0x44<<24`, `bl 0xaac9cc0`, `bl
0xa2f623c` — i.e. the `workq_deallocate`/destroy body inlined into the release path.
[O/I]

**Exactly what 27.2 adds:** (1) a per-proc lock (`casa`-ticket at `proc+0x58`, the
same `lck_mtx`-family idiom as `tty_lock`) held across the `p_wqptr` load and the
retain, serializing against the pointer's writer/clearer; (2) `os_ref_retain` on
`wq->wq_refcnt` (`wq+0x38`) with the `OS_REFCNT_MAX_COUNT` (`0x0FFFFFFF`) panic
guard; (3) a matching `os_ref_release` whose last-ref path runs the destroy.
[O, with the guard constant from `libkern/os/refcnt.c`]

### 2.4 Correction to the review's wording (A5)

* "B takes **proc lck_ticket**": observed lock at `proc+0x58` is the **`casa`-ticket
  `lck_mtx` family**, not `lck_ticket`. The only genuine `lck_ticket` here is
  `wq->wq_lock` (`ldadda #0x1000000` fast path). [O]
* "`ldadda #0x1000000` **saturation**": that instruction sequence is byte-identical
  to the fast path of macOS 27.2.1 `_lck_ticket_lock`, i.e. it is the **lock
  acquire**, not a refcount saturation step. The actual saturated-refcount guard is
  the `ldadd #1` + `-0xfffffff` (`OS_REFCNT_MAX_COUNT`) check on `wq+0x38`. [O]
* "`fill_procworkqueue` / **`workq_exit`**": only `_fill_procworkqueue` is localized
  and changed in the iOS delta (the only `pthread_workqueue.c` row in the 426-row
  set, and the only workqueue-named row in the KDK transfer). I could not localize a
  changed `workq_exit` in the stripped A/B images (it may be one of the unnamed rows,
  or unchanged; the helper source's claim that it takes the same lock is **[U]** from
  the binary side). The retain/release pair is nonetheless sufficient to keep the
  object alive once it is taken; the lock is what makes load+retain atomic against
  the clear.
* The three rows the task pointed at near `0xa72fd08` / `0xa7346e8` / `0xa73f248`
  are **not workqueue lifetime ops**. Their entire A→B deltas are the same small
  "unmunged-access-time" entitlement-flag propagation block:

```
; inserted in __mac_execve (A 0xa7346e8 -> B 0xa777c20, +10 insns),
; posix_spawn (A 0xa72fd08 -> B 0xa773218, +10) and the kern_fork.c function
; (A 0xa73f248 -> B 0xa782800, +8):
ldr  w8, [proc, #0x448] ; tst w8, #2
csel x0, xzr, xM, eq
adrp x1, "com.apple.private.vfs.unmunged-access-time"   ; B 0xfffffff00708da10
bl   <helper>
cbz  w0, skip
add  x8, proc, #0x450 ; mov w9, #8
ldset w9, w8, [x8]                       ; atomically OR bit 3 into proc flags
; fork additionally: ldr/tbz [parent+0x450] -> ldset bit 2 on [child+0x450],
; and copies bit 0 of [parent+0x6cc] to [child+0x6cc]
```

The `ldset` is the "rmw-atom:+1" that made the triage file these rows as lifetime;
they are a feature/entitlement plumbing change, not a UAF fix. [O]

### 2.5 Reachability from an unprivileged uid-501 app

* The syscall surface is `proc_pidinfo(pid, PROC_PIDWORKQUEUEINFO, 0, buf, 16)` →
  `proc_pidworkqueueinfo()` → `fill_procworkqueue()`. [O-src]
* `proc_pidinfo`'s policy check is `check_same_user = CHECK_SAME_USER` for this
  flavor; any process whose **uid matches** is allowed, subject to the MACF
  `mac_proc_check_proc_info` hook (the iOS sandbox hook may narrow this further).
  [O-src; sandbox narrowing **[U]**]
* Device receipts [O-dev]: `wdqscan 128` → `ok=0`, `short=[0:128]` (zero full
  records across pids 1…128; inconclusive because the scanned range includes
  root-owned/nonexistent pids), but **self works**: `self=ok(nthreads=7 run=2
  blocked=0 state=0)`. `wdqrace 10 4 1` → `spawned=0 reaped=0 calls=0`, `spawnErr=[1:
  57050]` — `posix_spawn` of a child was **EPERM** in that container, so the intended
  two-process oracle never ran.
* The race needs an *external* `fill_procworkqueue(target)` concurrent with the
  target's own teardown (`workq_exit` in the exit path or in the exec path at
  `mach_loader.c:1132`). The exit path serializes its own early fill
  (`kern_exit.c:702`) before `workq_exit` (`kern_exit.c:2390`), so a single-threaded
  self-trigger does not open the window; it takes pidinfo(target) from another
  process (same uid — all third-party iOS apps share uid 501) or a self-exec
  interleaving that the task-halt ordering makes narrow.

**Judgment.** The lockless-load/no-retain bug is instruction-level confirmed [O], but
a userland trigger was never exercised: spawn was EPERM, the foreign-pid scan was
inconclusive, and self-fill has no concurrent free actor. Reachability from an
unprivileged app is therefore **cannot-determine** — plausible only if
`PROC_PIDWORKQUEUEINFO` is permitted on a live same-uid peer (or the target exits
while an external caller hammers it), which the current device evidence does not
establish. The write shape is constrained lock-word writes into the freed workqueue
(panic/corruption), not a controlled primitive.

### 2.6 Proposed minimal on-device probe (workqueue)

1. Confirm the callable surface: `proc_pidinfo(getpid(), 12, 0, buf, 16)` returns 16
   (already observed working on device); log errno for every variant.
2. Establish a target: `posix_spawn` the app's own executable (log errno — prior
   attempt was EPERM), or use a second cooperating app/any same-uid process that can
   be made to exit.
3. Threads: 2–4 threads hammering `proc_pidinfo(target_pid, 12, 0, buf, 16)` while
   the target exits immediately (and a variant where the target re-execs itself);
   recreate targets in a loop. Also log whether `PROC_PIDWORKQUEUEINFO` on a live
   same-uid foreign pid returns a full 16-byte record (this single bit is the
   reachability gate).
4. Oracle: panic/backtrace in `fill_procworkqueue` (or an `os_refcnt:` panic / data
   abort on `wq` fields). Bounded; no heap grooming; stop on first positive.
5. The existing `wdqrace`/`wdqscan` helper already implements most of this; what it
   lacks is a spawn-capable container and a per-call errno log that separates
   sandbox denial from the ownership gate.

---

## 3. Explicit corrections to `unresolved_delta_review_2026-11-16.md` (A4/A5)

1. **A4 "5 sibling sites":** the lookup idiom is new in 4 (`process`, `touch`,
   `event`, `detach`); the attach already had it in 24A446. [O]
2. **A4's central change is missing from the row text:** the knote hook changes from
   PAC-signed `ptmx_ioctl *` to PAC-signed `tty *`; the per-call id→object lookup
   only makes sense with that change. [O]
3. **A5 "proc lck_ticket":** the added per-proc lock is `lck_mtx`-shaped
   (`casa`-ticket), not `lck_ticket`. [O]
4. **A5 "`ldadda #0x1000000` saturation":** it is the `lck_ticket_lock` fast path
   (identical to macOS 27.2.1 `_lck_ticket_lock`); the refcount saturation guard is
   the `ldadd #1` + `-0xfffffff` (`OS_REFCNT_MAX_COUNT = 0x0FFFFFFF`) check. [O]
5. **A5 "workq_exit":** not localized/changed in the iOS binary delta; only
   `_fill_procworkqueue` is confirmed. [U]
6. **The three nearby rows** (`0xa72fd08`, `0xa7346e8`, `0xa73f248`) are
   `com.apple.private.vfs.unmunged-access-time` flag propagation, not workqueue
   lifetime fixes. [O]
7. **Device status:** `open("/dev/ptmx")` failed 411,384/411,384 from the uid-501
   container, and child `posix_spawn` is EPERM there — both oracles are blocked by
   the container, not by the kernel bugs. [O-dev]

---

## 4. Verdicts

| Site | Verdict | Why |
|---|---|---|
| `tty_ptmx` kqops | **cannot-determine** | Genuine pre-fix UAF on the unrefcounted `ptmx_ioctl` stashed in the knote hook (deref, tty_lock, selinfo unlink); fixed by hook=`tty` + bounds/NULL-checked id→object lookup. Trigger is exactly `open("/dev/ptmx")` + EVFILT registration + close/kevent race. The only device attempt could not open the master (0/411,384), so app reachability is unproven. Not reachable-and-corruptible on the evidence; DoS/corruption-shaped if the gate opens. |
| `fill_procworkqueue` | **cannot-determine** | Genuine pre-fix unlocked/unretained `p_wqptr` load followed by ~35 dereferences and lock-word writes on a workqueue that `workq_exit` can free; fixed by proc lock + `os_ref_retain`/`os_ref_release` with the `OS_REFCNT_MAX_COUNT` guard. Syscall is callable at least for self; the concurrent-free oracle never ran (spawn EPERM), foreign-pid permission inconclusive. DoS/corruption-shaped, no controlled primitive. |

No kernel read/write primitive is claimed for either site. No file outside this
report was modified; the device was not touched.

---

## Appendix — reproduce

```
# function boundaries / mnemonic deltas (any pair)
python3 lab/kc/func_index.py
~/pwnenv/bin/python lab/kc/dis_va.py lab/kc/kernel-24A446.decompressed 0xfffffff00a7a3c00 64
~/pwnenv/bin/python lab/kc/dis_va.py lab/kc/kernel-24B119.decompressed 0xfffffff00a7e7590 132
~/pwnenv/bin/python lab/kc/dis_va.py lab/kc/kernel-24A446.decompressed 0xfffffff00a6fa200 85
~/pwnenv/bin/python lab/kc/dis_va.py lab/kc/kernel-24B119.decompressed 0xfffffff00a73d66c 200

# cross-check idioms against same-train macOS 27.2.1 exports
nm /System/Library/Kernels/kernel.release.t8142 | grep -E "tty_lock|tty_unlock|ttyfree|lck_ticket_lock|lck_mtx_lock|os_ref_retain"
```

Key symbol anchors: `_tty_lock` 0xfffffe00079e5c24, `_tty_unlock` 0xfffffe00079e3424,
`_ttyfree` 0xfffffe00079e5d94, `_lck_ticket_lock` 0xfffffe00073d0048,
`_lck_mtx_lock` 0xfffffe00073c91e4, `_os_ref_retain_internal` 0xfffffe0007b69190
(macOS 27.2.1). `OS_REFCNT_MAX_COUNT = 0x0FFFFFFF` (`libkern/os/refcnt.c:16`,
`~/sptm-resources/lab/tmp_work/xnu-12377.121.6`).
