<!--
[INPUT]: depends on the on-device panic report
         findings/data/panic-full-2026-12-03-125151.0002.ips, the 23E254
         kernelcache under lab/kc, lab/kext_callers.py:kext_regions(), the
         helper surface in JBApp/SSHServer.swift (cmdFiveTrack, cmdRace,
         cmdIOSCall, cmdIOSCliRace) and lab/spby_remote.py.
[OUTPUT]: the first device-observed kernel memory fault in this campaign: a
          kernel data abort (NULL mutex) reached from the IOSurface user
          client path through IOGPUFamily and AGXG17P, with the static VA of
          every frame, the faulting instruction, and the reproduction command.
[POS]: target evidence for leads.md row 9 (IOSurface) and a new lifetime/race
       lead; it is a kernel DoS receipt, not an address-selectable read/write.
-->

# Device-observed kernel panic — NULL mutex in the IOSurface ↔ IOGPU/AGX path

Date: 2026-12-03. Target: iPhone 16e (`iPhone17,5`, `t8140`), iOS `26.4.1`
/ build `23E254`, kernel `Darwin 25.4.0 root:xnu-12377.102.10~3`.


## 0. Result in one screen

A single helper command — `fivetrack` — **panicked the kernel**. The panic is a
`Kernel data abort` **inside the mutex-lock fast path** (`lock_mtx.c`), entered
from `com.apple.iokit.IOSurface`, which itself was called by
`com.apple.iokit.IOGPUFamily`, which was called by `com.apple.AGXG17P`. The
mutex pointer (`object+0xd8`) was `NULL`, so the first atomic access faulted at
address `0x8`.

This is a **device-observed kernel memory fault that is reachable from an app**
through the IOSurface user client. It is a **denial of service** as observed
(the fault is a read at `NULL+8`). No address selection was demonstrated, so it
is not yet an address-selectable `kread` or `kwrite`. It is the first
on-target kernel exception recorded in this campaign.

Standing verdict for this finding: `kread backend: NONE`, `kwrite backend:
NONE`. This adds: `kernel fault oracle: IOSurface/IOGPU/AGX null-mutex`.

## 1. The panic report (verbatim fields)

Source: `findings/data/panic-full-2026-12-03-125151.0002.ips`
(bug_type `210`), with `ResetCounter-2026-12-03-125223.ips` (device reset
12:52:23). Preserved copies sit beside this file.

```text
bug_type: 210
timestamp: 2026-12-03 12:51:51.00 -0600
os_version: iPhone OS 26.4.1 (23E254)
incident_id: C095F113-72C3-4FC8-98E7-A23289C74AC4

panic(cpu 4 caller 0xfffffff047ab18d0): Kernel data abort.
  at pc 0xfffffff0472b526c, lr 0xfffffff046adc3a0
  x0: 0x0            x8: 0x0            x9: 0x00000000000a1ae2
  x10:0x0000000000000008                 x19:0xffffffdf47602da0
  x22:0xffffffdf4760f1a0                 x23:0x00000000ffffffff
  esr: 0x0000000096000005   far: 0x0000000000000008
```

Kernel uuid `6FA91251-369C-37ED-A7B9-77556308FE4E`; kernelcache uuid
`A77AF718-FAB3-BB3C-3CEA-B03B9DCC8795`.

Slide arithmetic (from the report header) used for every mapping below:

```text
KernelCache base : 0xfffffff043bdc000   KernelCache slide: 0x3cbd8000
  => static kernelcache base = 0xfffffff007004000   ( == KB )
static VA = runtime VA - 0x3cbd8000
```

## 2. The faulting instruction and function

Fault PC `0xfffffff0472b526c` → static `0xfffffff00a6dd26c`.

```text
0xfffffff00a6dd258  bti      c                  <- function entry
0xfffffff00a6dd25c  mov      x8, #0
0xfffffff00a6dd260  mrs      x1, tpidr_el1
0xfffffff00a6dd264  ldr      w9, [x1, #0x4e0]   <- current thread, per-cpu
0xfffffff00a6dd268  add      x10, x0, #8
0xfffffff00a6dd26c  casa     x8, x9, [x10]      <<<< FAULT  (x0 = NULL -> addr 0x8)
0xfffffff00a6dd270  cmp      x8, #0
0xfffffff00a6dd274  b.ne     #0xfffffff00a6dd27c   ; contended -> slow path
0xfffffff00a6dd278  ret
```

The adjacent function at `0xfffffff00a6dd1f8` references the literals
`'Mutex to destroy still has waiters: %p: <…> @%s:%d'` (`0xfffffff007050231`)
and `'lock_mtx.c'` (`0xfffffff00705028f`). The faulting function is therefore
the **`lock_mtx.c` mutex fast-path acquire**: a 64-bit `casa` that installs the
current thread into the lock word at `mtx+8`, expecting the old value `0`. With
`x0 = NULL` the access is `NULL + 8`.

## 3. The IOSurface caller

Panic `lr 0xfffffff046adc3a0` → static `0xfffffff009f043a0`, inside
`com.apple.iokit.IOSurface` (`__text` `0xfffffff009eddfa0`). Function entry
`0xfffffff009f0435c` (+0x263bc):

```text
0xfffffff009f0435c  pacibsp
0xfffffff009f04360  sub      sp, sp, #0x60
0xfffffff009f04378  mov      x20, x3
0xfffffff009f0437c  mov      x21, x2
0xfffffff009f04380  mov      x19, x1
0xfffffff009f04384  mov      x22, x0
0xfffffff009f04388  adrp     x8, #0xfffffff008180000
0xfffffff009f0438c  ldr      x8, [x8, #0xd0]
0xfffffff009f04390  ldr      x8, [x8]
0xfffffff009f04394  str      x8, [sp, #0x18]        ; stack canary
0xfffffff009f04398  ldr      x0, [x0, #0xd8]        ; x0 = this->0xd8  (= NULL)
0xfffffff009f0439c  bl       #0xfffffff00a6dd258    ; lock(this->0xd8)
0xfffffff009f043a0  mov      x2, sp                 <-- panic lr
0xfffffff009f043a4  mov      x0, x22
0xfffffff009f043a8  mov      x1, x20
0xfffffff009f043ac  bl       #0xfffffff009f03d74    ; locked operation
0xfffffff009f043b4  ldr      x0, [x22, #0xd8]
0xfffffff009f043b8  bl       #0xfffffff00a6ddd88    ; unlock(this->0xd8)
```

So `IOSurface::<op>(this, x1, x2, x3)` locks the mutex pointer held at
`this+0xd8`. `this+0xd8` was `NULL`.

### 3.1 `+0xd8` is an optional lifecycle mutex

Scanning the IOSurface `__text` for `[. , #0xd8]` shows **7 writes** and 252
reads. Two are pointer writes and the rest are 32-bit state (the field is
overloaded across IOSurface object kinds):

```text
0xfffffff009effd58  str  x0,  [x19, #0xd8]    ; set  mutex pointer
0xfffffff009f000b0  str  xzr, [x19, #0xd8]    ; clear mutex pointer
0xfffffff009ef7974  str  wzr, [x0,  #0xd8]    ; 32-bit state (other kind)
0xfffffff009ef7f20  str  wzr, [x0,  #0xd8]
0xfffffff009ef8dbc  str  w26, [x21, #0xd8]
0xfffffff009ef8f98  str  w24, [x21, #0xd8]
0xfffffff009ef96e4  str  wzr, [x19, #0xd8]
```

A pointer that is set on one path and cleared with `str xzr` on another is the
signature of an **on-demand lifecycle lock**. The fault occurs when the
`+0xd8`-locking operation runs while the pointer is `NULL` — i.e. the object
was used after the lock was cleared (teardown / use-after-free class) or before
it was created. The GPU path below takes a reference to the surface and enters
this operation from a different thread than the teardown.

## 4. The full call chain (inner → outer, static VAs)

Every frame resolved with `kext_regions()`:

```text
com.apple.kernel   0xfffffff00a6dd26c  lock_mtx.c fast-path lock   <-- FAULT
com.apple.iokit.IOSurface  0xfffffff009f043a0  +0x26400  (fn 0x9f0435c, locks this+0xd8)
com.apple.iokit.IOSurface  0xfffffff009efba48  +0x1daa8
com.apple.iokit.IOSurface  0xfffffff009eead54  +0xcdb4
com.apple.iokit.IOSurface  0xfffffff009eee3fc  +0x1045c
com.apple.iokit.IOSurface  0xfffffff009f05d9c  +0x27dfc   (fn 0x9f05d74)
com.apple.iokit.IOGPUFamily 0xfffffff009c186ec +0xf2cc    (fn 0x9c1868c, locks this+0x20)
com.apple.iokit.IOGPUFamily 0xfffffff009c276a8 +0x1e288   (fn 0x9c2767c)
com.apple.AGXG17P          0xfffffff0082c8354 +0x455e4
com.apple.AGXG17P          0xfffffff0082c73e4 +0x44674
com.apple.AGXG17P          0xfffffff0082ca4b0 +0x47740
com.apple.kernel           0xfffffff00addbf88 / 0xfffffff00add8b18 / 0xfffffff00add93f8
com.apple.kernel           0xfffffff00a65d7ac  (arm64e thread-return trampoline)
```

`Kernel Extensions in backtrace` in the report confirm the same set:
`com.apple.iokit.IOSurface(393.5.7)`, `com.apple.iokit.IOGPUFamily(130.13)`,
`com.apple.AGXG17P(350.37)`.

The boundary that matters: `IOGPUFamily+0xf2cc` locks **its own** object
(`this+0x20`) and then calls IOSurface (`0xfffffff009f05d74`), which looks up a
**second** object (`x20 = [iogpu_obj+0x28]`) and calls
`IOSurface+0x27dfc` → … → `IOSurface+0x263bc`, which locks `surface+0xd8`. The
`+0xd8` was `NULL`. So the chain is a GPU submission that holds an IOSurface
reference whose lifecycle mutex is gone.

## 5. How it was triggered (device-side)

Channel: `iproxy 2224` → helper SSH bridge (`lab/spby_remote.py`), app
`com.sptm-lab.SPBYHelper2`, uid 501.

Command that panicked:

```text
python3 lab/spby_remote.py --host 127.0.0.1 run "fivetrack"
```

Observed sequence: the SSH connection dropped mid-command
(`Connection to 127.0.0.1 closed by remote host.`); SSH handshake then reset
5/5 times; `idevicecrashreport` pulled
`panic-full-2026-12-03-125151.0002.ips` and `ResetCounter-2026-12-03-125223.ips`.
`ideviceinfo` still reports `26.4.1`, and
`xcrun devicectl device process launch … com.sptm-lab.SPBYHelper2` relaunched
the helper — the phone is intact; only the app process died with the kernel.

`fivetrack` bundles five probes ([1/5] `cmdRace classic` → VideoToolbox/AVE
decode on IOSurfaces; [2/5] NECP; [3/5] IOSurface read/write selectors +
`iosclirace`; [4/5] IMF; [5/5] ASTC). Because the GPU (AGX/IOGPU) frames are in
the backtrace and only the GPU paths submit AES/GPU work over IOSurfaces,
[1/5] `cmdRace` (its VideoToolbox AVE client decodes into IOSurface-backed
`CVPixelBuffer`s) is the prime suspect; not yet isolated to one sub-probe.

The 12-01 `race_debug.log` tail is unchanged, so the panic pre-empted the next
trace write.

### 5.1 Isolation attempt — nondeterministic (race), device survived

The five `fivetrack` probes were then run **individually with streamed markers**
over one interactive session (so a panic would localize the step). None fired:

```text
==STEP1-race-classic==   race 4 2 classic 4 64          -> ran, all verdicts pte/non-structured, 0 hits, no panic
==STEP2-ioscall-17==     ioscall 17 async pin           -> ASYNC sel 17 -> 0x00000000
==STEP3-ioscall-5==      ioscall 5 pin sync             -> 0xe00002c2
==STEP4-ioscall-19==     ioscall 19 pin st=8 sto=256    -> sel 19 -> 0x00000000
==STEP5-iosclirace==     iosclirace secs=12 churn=2 storm=2 sel17=24
      churn open/close cycles: 223085 (open errors 0)
      sel17 async inserts: 4405525 calls, ok=3080729 dup=0 err=1324796
        rc histogram: badArg 37687, other 1287109 (0x10000003=1265917, 0xfffffecc=21192)
      surface create+drop: 104597   lookups: 4590661 (misses 3999758)
      survived: no panic.
==ALLDONE==   (ssh rc=0, device up)
```

Conclusion: the fault is a **race**, not a deterministic single-command trigger.
It fired once out of the (superset) `fivetrack` run and did not fire in a
heavier isolated pass. This is consistent with the §3.1 reading — a lifetime
race on `surface+0xd8` between a GPU submission and the surface's teardown —
and not with a plain argument-driven out-of-range access. The single observed
panic remains the receipt; no second panic was produced.

## 6. What this is and is not

What is established on the target:

- An app-reachable IOSurface user-client path reaches `lck_mtx_lock(NULL)` and
  panics the kernel. **Kernel fault oracle: confirmed on `23E254`.**
- The failing lock field is `surface+0xd8`, an optional lifecycle mutex that is
  set with a pointer and cleared with `str xzr`.
- The entry to that operation is through `IOGPUFamily` and `AGXG17P` — a GPU
  submission — not a plain synchronous selector.

What is **not** established:

- No address selection. The fault address is exactly `NULL+8`; the caller does
  not supply the lock pointer. This is a crash, not a `kread`/`kwrite`.
- The precise `fivetrack` sub-probe is not isolable by single command: all five
  ran clean when replayed individually (§5.1), so the trigger is a race, not
  one deterministic call.
- Whether `surface+0xd8` can be made non-NULL and attacker-chosen. If it could,
  the `casa x8(=0), x9(=thread), [value+8]` in §2 is a conditional write of the
  current-thread pointer to `value+8`; that path is **hypothetical** and is not
  claimed. Typed `kalloc_type` allocation makes `+0xd8` reallocation with a
  chosen value a separate problem.

## 7. Relation to the static leads

This lands on the same kext as the app-openable bound-delta sweep's
`IOSurface` row (`leads.md` row 9): the later builds add list-unlink integrity
checks (`0xfffffff009edeba4`, first `24A446`) that the target lacks. A missing
lifecycle guard producing a NULL-lock use is consistent with that delta. It
does not by itself date the fault to a specific advisory.

## 8. Next steps

1. Treat it as a race: re-run the heavier `fivetrack` (or `iosclirace` with more
   churn/threads/longer window) to catch a second occurrence and confirm the
   same fault PC (`0xfffffff0472b526c` / IOSurface `0x9f0435c`). Every candidate
   panic costs a reboot; stop at the first confirmation.
2. Once reproduced, decide whether the `+0xd8` slot can be influenced
   (reallocation with typed alloc, or a caller that supplies the object).
3. Keep the device on `23E254`; no flash/restore.

## 9. Receipts

- `findings/data/panic-full-2026-12-03-125151.0002.ips` (1.35 MB, version 15)
- `findings/data/ResetCounter-2026-12-03-125223.ips`
- host tooling: `lab/kext_callers.py`, `lab/spby_remote.py`
- helper source: `JBApp/SSHServer.swift` (`cmdFiveTrack` @11991, `cmdRace`
  @3153, `cmdIOSCall` @3724, `cmdIOSCliRace` @11037)

