# Core-kernel UAF candidate trace: `posix_spawn` cleanup (2026-11-07)

## Scope and limits

Focused 24A446 → 24B119 investigation of the generic Apple kernel UAF advisories
CVE-2026-84495 / CVE-2026-112474. Apple's records name no subsystem or trigger,
so this report identifies a **reachable lifetime-change candidate**, not a
CVE-to-function attribution. It does not establish a UAF or kernel write.

## Binary-diff funnel [O]

- `lab/kc/kext_delta_scan_kernel.json`: 497 content-paired changed-function
  candidates in `com.apple.kernel`.
- A Capstone mnemonic comparison found 106 candidates with an increase in an
  atomic/lifetime-like mnemonic (`casa`, `ldadd`, `swp`, etc.). This is a
  heuristic filter only; most such operations are ordinary refcount/state
  management.
- Re-running `lab/kc/syscall_surface.py --mach` over the two kernelcaches gave:

  ```
  bsd_syscall_table entries: 558 (idx 0..557)
  mach_trap_table entries : 128
  reachable from 686 entry points: 6100
  changed AND reachable: 365
  ```

## Strongest inspected syscall-root candidate [O]

One lifetime-change candidate is on the static `posix_spawn` call graph:

```text
BSD syscall 244 (posix_spawn)
  → 0xfffffff00a732954
  → 0xfffffff00a72bf34
  → 0xfffffff00a7dabc0
  → 0xfffffff00a6f754c   (24A446)
```

Content pairing maps the final function to `0xfffffff00a73a95c` in 24B119.
Its A/B shape is consistent with serialized teardown/state handling:

- 24A446 detaches the object at `[x0+0x638]` using `swp`, then walks and
  releases child/list references.
- 24B119 first CASes a state/owner word at `[x0+0x58]`; a failed CAS takes a
  retry/wait path before continuing the same teardown.

The A-side caller branch leading to the candidate is `0xfffffff00a7db1b4` →
`0xfffffff00a7db1d8`:

```text
0xfffffff00a7db124  ldr x9, [x21,#0x10]       ; descriptor length
0xfffffff00a7db128  cmp x9, #0xfff
0xfffffff00a7db12c  b.hi ...
...
0xfffffff00a7db148  tbz w28,#8, ...           ; bit 8 must be set to continue
0xfffffff00a7db150  ldr x22,[x0,#0x18]        ; object returned by helper
0xfffffff00a7db154  cbz x22, ...               ; object must be non-null
0xfffffff00a7db158  ldr x0,[sp,#0x48]
0xfffffff00a7db15c  bl  0xfffffff00a287ce8    ; state/ref helper
0xfffffff00a7db160  cbz w0, 0xfffffff00a7db1b4 ; zero selects cleanup
...
0xfffffff00a7db1d4  mov x0,x22
0xfffffff00a7db1d8  bl  0xfffffff00a6f754c    ; candidate cleanup
```

So a permitted spawn must reach this descriptor/action case with bit 8 set,
produce a non-null object at `+0x18`, and have the state/reference helper return
zero. This narrows the dynamic question; it does not show that an ordinary
`/bin/sh` attempt satisfies those conditions.

The address is reachable from the ordinary BSD syscall entry, but the CAS
could be generic race hardening. No source-level CVE mapping or controllable
freed-object reuse is proven. Another reachable atomic candidate at
`0xfffffff00a5b297c` resolves via strings to `igi_remref` in `igmp.c`; that is
the previously closed multicast/interface-teardown family, not evidence for
84495/112474.

## Bounded live reachability probe [O]

The helper's SSH exec path attempts `posix_spawn("/bin/sh")`; iOS rejects it
with `EPERM`. Eight concurrent SSH sessions exercised that failure path:

```
probe=0 ssh_rc=0 [spby] /bin/sh unavailable (posix_spawn EPERM) ... mobile ... uid=501
probe=1 ssh_rc=0 [spby] /bin/sh unavailable (posix_spawn EPERM) ... mobile ... uid=501
probe=2 ssh_rc=0 [spby] /bin/sh unavailable (posix_spawn EPERM) ... mobile ... uid=501
probe=3 ssh_rc=0 [spby] /bin/sh unavailable (posix_spawn EPERM) ... mobile ... uid=501
probe=4 ssh_rc=0 [spby] /bin/sh unavailable (posix_spawn EPERM) ... mobile ... uid=501
probe=5 ssh_rc=0 [spby] /bin/sh unavailable (posix_spawn EPERM) ... mobile ... uid=501
probe=6 ssh_rc=0 [spby] /bin/sh unavailable (posix_spawn EPERM) ... mobile ... uid=501
probe=7 ssh_rc=0 [spby] /bin/sh unavailable (posix_spawn EPERM) ... mobile ... uid=501
MiPhone ... connected (iPhone SE (3rd generation), iPhone14,6)
```

This establishes a reachable, repeatable failed-spawn path and device survival;
it is **not** a race win, kernel write, or privilege change. The helper remains
uid 501.

## App-bundle spawn probe [O, live]

`JBApp/SSHServer.swift` now has a bounded `spawnprobe [1..16]` command that
`posix_spawn`s the signed app-bundle executable with `--spawn-child-exit` and
waits for status 0. The child exits in `JBAppApp.init` before starting UI/helper
services. Release build succeeded and embeds provisioning profile UUID
`12e441c0-f9ad-4e0f-9740-448afc3eb1b5`. After trust was restored, the device
accepted the launch and the command ran:

```
spawnprobe: image=app-bundle iterations=4 spawned=0 child_exit0=0 spawnErrors=[1: 4] waitErrors=[:] uid=501
```

All four attempts to spawn the app's own signed executable returned `EPERM`
(errno 1). Thus the putative POSIX-spawn trigger does not reach a successful
child lifecycle from this app sandbox in this configuration. The device
remained connected. This is a negative reachability result—not a kernel write,
race win, CVE attribution, or privilege change. A trigger through some distinct
app-permitted process-creation interface remains unproven.

Four concurrent SSH sessions each ran `spawnprobe 1`; all four again returned
`spawned=0`, `spawnErrors=[1: 1]`, `uid=501`, and the iPhone remained connected.
This is only bounded contention on the denied-exec path. Because no child could
be created, the intended spawn/exit lifecycle race was **not** exercised.

## Non-`posix_spawn` syscall-root pass [O]

Filtered the 497 changed core-kernel function pairs for added atomic/refcount
instructions, then intersected them with the BSD+Mach reachable graph while
excluding the already blocked `posix_spawn` (BSD 244), excluded NECP (BSD 502),
and the NECP matching path (BSD 460). This leaves 31 heuristic candidates; the
atomic delta is not itself proof of a UAF. The prominent ordinary-call roots
include `mlock` (BSD 203), `getpeername` (BSD 31), `proc_info` (BSD 336), and
`memorystatus_get_level` (BSD 453).

The clearest non-excluded lifetime-shaped lead in this pass is the candidate
at `0xfffffff00a6fa200`, reachable from `proc_info` (BSD 336), content-paired
to `0xfffffff00a73d66c` in 24B119:

- A (24A446) reads a task-associated pointer from `[x0+0x638]`, validates
  its state, fills a task-info record, then drops a reference through a helper.
- B (24B119) adds a CAS gate at `[x0+0x58]`, increments a reference counter
  at `[object+0x38]`, and performs additional atomic state/refcount transitions
  around record generation and release.
- The function is in the static reach set of `proc_info`, which is callable
  from an ordinary process, unlike the blocked child-spawn route.

The flavor mapping is now resolved:

```text
syscall 336 proc_info(callnum, pid, flavor, arg, buffer, buffersize)
  → proc_info_internal(...)
  → proc_pidinfo(...)
  → flavor == PROC_PIDTASKINFO (4)
  → proc_pidtaskinfo(p, &ptinfo)
  → fill_taskprocinfo(task, &ptinfo)
```

The source evidence is `bsd/kern/syscalls.master` (syscall 336),
`bsd/sys/proc_info.h` (`PROC_PIDTASKINFO == 4`), and
`bsd/kern/proc_info.c` (flavor dispatch, then `proc_pidtaskinfo`, which gets
`proc_task(p)` and calls `fill_taskprocinfo`). The latter implementation is in
`osfmk/kern/bsd_kern.c`. In the binary call graph the tiny wrapper at
`0xfffffff00a7ef2f4` zeroes the output pair and calls `0xfffffff00a6fa200`.
Thus flavor 4 is the specific proc_info route, rather than an inferred generic
path. `proc_taskinfo` is 96 bytes (six `uint64_t` and twelve `int32_t` fields).

Added bounded `taskinfoprobe [1..4096]` to `JBApp/SSHServer.swift`; it calls
public `proc_pidinfo` for the helper's own PID, flavor 4, and an exactly sized
96-byte buffer. Release build succeeded; the app installed and launched. Live
results:

```
taskinfoprobe: call=proc_info(336) flavor=PROC_PIDTASKINFO(4) pid=self(768) bytes=96 iterations=32 full=32 short=0 errors=[:] uid=501
taskinfoprobe: call=proc_info(336) flavor=PROC_PIDTASKINFO(4) pid=self(768) bytes=96 iterations=16 full=16 short=0 errors=[:] uid=501
taskinfoprobe: call=proc_info(336) flavor=PROC_PIDTASKINFO(4) pid=self(768) bytes=96 iterations=256 full=256 short=0 errors=[:] uid=501
```

This confirms successful repeated reachability of the specific helper from the
live app. It exercises ordinary same-task info collection only—not a race,
stale reference, or kernel write. The `getpeername` atomics resolve to the already audited
IGMP/network reference paths; the larger networking changes include the
excluded NECP path. The `mlock`/memorystatus candidates likewise need function
identity and argument-path confirmation before an on-device lifecycle test.

### Primitive viability check: `PROC_PIDTASKINFO` is output-only [O]

Source inspection tightens the result: `fill_taskprocinfo()` in
`osfmk/kern/bsd_kern.c` acquires the task lock, reads task/map/ledger/thread
statistics, and fills a kernel-local `struct proc_taskinfo`. The public
`proc_pidinfo()` path subsequently copies this record out to the caller. The
relevant source operations are `task_lock(task)`, the thread-list read loop,
and stores to `ptinfo->pti_*` fields; there is no attacker-selected kernel
destination or kernel-object field write in this data path. The new 27.2
atomics protect state/refcount transitions, but that alone does not change the
output-only data flow into a kernel-write primitive.

Therefore this exact flavor is now a **confirmed reachable, non-primitive**
lead, not a candidate to race further for kernel R/W. Repeated successful live
queries validate reachability, not corruption. No additional stress was run
after the mapping because it would exercise the same read-only collection path
without supplying evidence toward a kernel write.

## Separate unresolved core indirect-dispatch lead [O, not yet a primitive]

As a distinct route, re-opened the shallow syscall-rooted dispatch listed in
`results/wsA_indirect_paths.md`: syscall root `accept_nocancel` at
`0xfffffff00a7ce558` reaches `0xfffffff00a79d3d8`, whose path contains the
indirect call at `0xfffffff00a79db24`. The dispatch is:

```text
0xfffffff00a79daf4  ldrsw x8, [x19,#0xb8]
0xfffffff00a79daf8  adrp  x9, 0xfffffff00ad43000
0xfffffff00a79dafc  add   x9, x9, #0xf48       ; table 0xfffffff00ad43f48
0xfffffff00a79db00  add   x10, x9, x8, lsl #6
0xfffffff00a79db14  ldr   x8, [x10,#0x28]
0xfffffff00a79db24  blraa x8,x17
```

The outer operation code is compared against a finite set of constants earlier
in the caller, but this table index is loaded from an object field and is not
visibly range-checked at the dispatch site. Additional provenance from the
callers shows this is not simply the `accept()` file descriptor argument:
caller `0xfffffff00a7a03b4` decodes ioctl-style request values in `x1` (including
the `0x800474xx` terminal-control range) and then calls the dispatcher with its
`x0` object; other callers include `0xfffffff00a7a2a88` and
`0xfffffff00a8b1ba4`. The `accept_nocancel` tag in the broad indirect-reach
inventory is a reachability-class tag, not proof that `accept()` controls this
particular object or index.

The XNU source confirms the public ioctl path enters through `ioctl`/`fo_ioctl`,
but the object passed by these internal callsites does not match the small
`fileglob`/`fileproc` types, and the exact type corresponding to `x19` remains
unresolved. A broad scan finds hundreds of unrelated `+0xb8` stores across the
kernel, so offset-only matching cannot identify the producer. The operation
request is validated separately, but that is not a bounds check on the signed
index. Result: this remains an indirect-call surface, **not** proof of an OOB
access or kernel write, and not an actionable live trigger. No device test was
run; the specific object type and its constructor/writers are still required
before a meaningful test can be designed.

### Vnode-layout cross-check [O]

The source-level vnode ioctl route is confirmed: `sys_generic.c::ioctl` dispatches
through `fo_ioctl`; `vfs_vnops.c::vn_ioctl` obtains the vnode from the fileproc;
and `vfs/kpi_vfs.c`'s `VNOP_IOCTL` wrapper uses
`vp->v_op[vnop_ioctl_desc.vdesc_offset]`. The ioctl descriptor and argument
structure are in `bsd/sys/vnode_if.c` and `bsd/sys/vnode_if.h`. This establishes
the generic ioctl route, but does **not** identify the earlier `[x19+0xb8]`
field as `v_op`: source `struct vnode` places `v_op` after the `v_holdcount`,
`v_name`, `v_parent`, and `v_lockf` fields, while the dispatch uses a signed
32-bit load and scales it as an index into a 64-entry custom table. No layout
artifact for the precise 24A446 build or matching object initializer has been
found to reconcile that with the vnode layout. In particular, do not infer
that a user ioctl command controls this index. The exact object/type and its
`+0xb8` writer/bounds remain unresolved; no app-side probe is warranted yet.

### Register provenance refinement [O]

Disassembling the dispatch prologue confirms `mov x19, x0` at
`0xfffffff00a79d3fc`; the indexed field is therefore at `+0xb8` of the first
argument object passed to this routine, not a pointer loaded into `x19` later.
At the sink, `x19` is also passed as argument 1 to the selected callback
(`mov x1, x19` immediately before `blraa`). This narrows provenance but does
not provide a C type: the stripped 24A446 symbol map has no symbol at the
dispatcher or its wrapper, and the available source path explains generic
ioctl/VNOP dispatch without matching this custom 64-entry record layout.
No initializer or writer has been proven to target this same object field.

Validation output from the target binary:

```text
0xfffffff00a79d3fc  mov x19, x0
0xfffffff00a79daf4  ldrsw x8, [x19, #0xb8]
0xfffffff00a79db00  add x10, x9, x8, lsl #6
0xfffffff00a79db14  ldr x8, [x10, #0x28]
0xfffffff00a79db1c  mov x1, x19
0xfffffff00a79db24  blraa x8, x17
```

This resolves the register identity (the first-argument object) but not its
runtime type or field producer. The next useful artifact would be matching
24A446 private type/debug metadata or a source/binary mapping for the
dispatcher’s enclosing subsystem; absent that, scanning unrelated `+0xb8`
stores or triggering generic ioctl traffic cannot establish a field writer or
kernel-write condition. No device probe was performed.

### Verified source mapping: PTY line-discipline dispatch [O]

The custom record layout is now identified as XNU's `struct linesw`, and the
first-argument object is `struct tty` (`tp`). This corrects the earlier generic
ioctl/VNOP hypothesis: the relevant dispatch is the PTY input-character path,
not `VNOP_IOCTL`.

Evidence for the source-to-binary mapping:

- The sink uses 64-byte rows and loads the callback at row `+0x28`.
- `bsd/sys/conf.h::struct linesw` has eight function pointers, with `l_rint`
  exactly at `+0x28`; its callback signature is `(int c, struct tty *tp)`.
- The sink's argument setup loads one byte through `x20` into `w0`, passes
  `x19` as `x1`, and calls the function pointer. The dispatcher prologue sets
  `x19 = x0`, so this is `(input_char, tp)`.
- `bsd/kern/tty_dev.c::ptcwrite` contains the matching source expression at
  line 924: `(*linesw[tp->t_line].l_rint)(*cp++, tp)`, while holding the tty
  lock. The custom table at `0xfffffff00ad43f48` has eight 64-byte rows, as
  expected for `linesw[MAXLDISC]`.

Therefore `[x19+0xb8]` is the `struct tty` line-discipline selector
`tp->t_line`, and the dispatch target is `linesw[tp->t_line].l_rint`.

The field's source-level lifecycle is bounded:

- `tty.c` initializes/reset it to `TTYDISC` (`tp->t_line = TTYDISC`).
- The only assignment from a requested selector is in `TIOCSETD`; it rejects
  `t < 0` or `t >= nlinesw` before assigning `tp->t_line = t`.
- `tty_conf.c` defines `MAXLDISC` as 8, declares `linesw[MAXLDISC]`, and sets
  `nlinesw` from that array length. Registration and deregistration also check
  the index against `MAXLDISC` before modifying a row.
- `ptcwrite` holds `tty_lock(tp)` over the `t_line`-indexed callback. The
  `TIOCSETD` path runs through the tty ioctl locking path, so the ordinary
  selector update and callback dispatch are serialized.

This resolves the concrete object, field, initializer, writers, table extent,
and normal bounds checks. It does **not** establish a kernel-write primitive:
the table contains kernel-selected line-discipline callbacks, and ordinary
user input only selects a character passed to the valid callback. No evidence
of out-of-range `t_line`, lock bypass, stale tty, or callback-controlled
kernel destination was found. Consequently no device probe was added for this
dispatch; it is now a closed, bounded callback route unless separate evidence
shows corruption of the tty object or a bypass of the validated setter.

## Objective status

No kernel read/write primitive has been observed, no `ucred` field has been
patched, and every live identity check remains uid 501. The proc_info-rooted
candidate is a static lead only; it is not presented as a successful exploit
or as attribution to CVE-2026-84495/112474.

## Distinct copyin-destination pass [O]

As a separate app-to-kernel-write search, reran
`/usr/bin/python3 lab/kc/copyin_dst.py --class MEM --all`. It reports six
kernel `copyin` sites where the heuristic sees the destination register loaded
from memory:

```text
0xfffffff00a37dd7c  func 0xfffffff00a37dccc
0xfffffff00a7377ac  func 0xfffffff00a73718c
0xfffffff00a75b364  func 0xfffffff00a75b05c
0xfffffff00a760114  func 0xfffffff00a760054
0xfffffff00a7c76a4  func 0xfffffff00a7c75e8
0xfffffff00a7d01ec  func 0xfffffff00a7d00d4
```

Triage found no new primitive:

- `0xfffffff00a7377ac` is in the BSD 61 (`chroot`) reachable closure, but the
  actual call setup is `ldr x1, [sp,#0x88]`; the destination is a stack buffer.
  This is a false positive from the classifier's `MEM` tag, which labels any
  load into `x1` as memory-backed without distinguishing stack-relative loads.
- `0xfffffff00a7c76a4` is the `soopt_mcopyin` helper path from `setsockopt`.
  In `uipc_socket.c`, `soopt_mcopyin` copies user bytes to `mtod(m)` in an
  mbuf allocated by the socket-option allocation path, with the copy length
  capped by `m->m_len`; this is not an attacker-chosen kernel destination.
- `0xfffffff00a7d01ec` is in the `sockargs` copy path used by socket syscalls.
  `uipc_syscalls.c::sockargs` rejects `buflen > INT_MAX/2`; for `MT_SONAME` it
  additionally requires `buflen <= SOCK_MAXADDRLEN` and the minimum sockaddr
  size, caps allocations at `MCLBYTES`, allocates an mbuf, then copies into
  `mtod(m)`. This is an allocated mbuf destination, not a user-selected kernel
  pointer.
- `0xfffffff00a75b364` is the NECP-related entitlement path (excluded route).
- `0xfffffff00a37dd7c` and `0xfffffff00a760114` were not reachable from the
  enumerated BSD syscall or Mach-trap roots in the direct call graph.

Thus this distinct pass has not produced a kernel-write primitive. It also
shows why the `MEM` classification is only a prioritization heuristic: a
memory/stack load is not evidence that user input can choose a kernel
destination. No live probe was justified by these sites.

## F1OOB plane-geometry getter/caller follow-up [O]

Followed the explicit residual from `STATUS.md` §174 by examining the two
IOSurface kext functions that return the stored wrapped fields:

- `0xfffffff009c5012c` loads `w0 = [plane + 0x34]` (data-region bytes/slice).
- `0xfffffff009c501ec` loads `w0 = [plane + 0x38]` (header-region bytes/slice).

Both first validate `planeIndex < [surface + 0x98]`, check the plane array at
`[surface + 0x308]`, then verify `index * 0x3c + 0x3c` stays within the array
length `[surface + 0x310]` and that pointer arithmetic does not overflow. Each
returns the field as a scalar; neither writes memory nor uses the wrapped value
to calculate an address. This is consistent with accessors, not an OOB sink.

Caller/reference checks on the full 24A446 image:

```text
refs.py 0xfffffff009c5012c -> direct bl callers: 0; data pointer refs: 0
refs.py 0xfffffff009c501ec -> direct bl callers: 0; data pointer refs: 0
iosurface_vtable_slot.py ... <both addresses> -> no vtable slot contains either
```

The addresses therefore have no statically identified direct caller, chained
function-pointer reference, or C++ vtable slot in this kernelcache. A hidden
dynamic dispatch cannot be excluded solely from these static scans, but there
is no verified app-reachable caller to test. This getter path does not validate
the F1 wrap as a kernel write and does not justify another device probe. The
previous §174 within-kext result stands; this additional cross-reference pass
found no new consumer or write effect.
