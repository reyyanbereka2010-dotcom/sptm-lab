# Harness audit + new kernel finding: `proc_info` sub-call 9 ignores the caller's declared buffer size

Date: 2026-11-27
Device: iPhone14,6 (A15), iOS 27.0.1 build 24A446 (Darwin 27.0.0 / xnu-13432.2.10~2)
Triggered by: user asking whether the sysctl campaign could report false positives/negatives.

---

## Part 1 — Harness audit: both failure modes were present

### 1a. FALSE NEGATIVE — the leak oracle was switched off for three phases

`KFuzz.c` gates the "wrote past the length it was handed" oracle (OVER-DECLARED):

```c
} else if ((c->phase == PH_SWEEP || c->phase == PH_IOCTL) && c->declared > 0) {
```

Phases are `PH_SWEEP=1, PH_RAND, PH_SYSCTL, PH_ATTR, PH_PROC, PH_ONE, PH_MACH, PH_IOCTL`.
So **`sysctl`, `attrlist` and `proc_info` could never report that class at all** — only a gross
overflow past the whole 8 KiB guarded region. Those phases *do* set `declared` and stage a
pointer at the region start, so the oracle applies to them; the gate was simply wrong.

Fix: `|| c->phase == PH_SYSCTL || c->phase == PH_ATTR || c->phase == PH_PROC`.

### 1b. FALSE POSITIVE — the harness counted its own staging write as the kernel's

Once enabled, the sysctl phase immediately reported **768 OVER-DECLARED hits**
(`declared=4/8, wrote_max=16`). All 768 were artifacts:

- The oracle measures `ck.wm[b]` for `b = kfz_first_ptr(sysent)`, which for sysctl is
  **args[0] — the MIB buffer** (the length argument `oldlenp` actually bounds `oldp` = args[2]).
- `kfz_prefill()` stages the MIB with `memset(mib, 0, 16)` — **16 bytes written by the harness**.
- `kfz_bufs_check()` computed the watermark against the *pristine fill pattern* rather than the
  post-staging state, so the harness's own 16-byte write was reported as a kernel write.
  `g_expect[]` exists for exactly this purpose but is only ever initialised to the fill pattern
  (line 260) — the intended mechanism was never wired up.

Independent confirmation of the arithmetic: hits = 2 size rungs (declared 4 and 8) × 48 leaves ×
2 ops × 4 namespaces = **exactly 768**.

Independent confirmation by a different method: a hand-written walk of all **364 existing sysctl
nodes** (`sysctlprobe`, universal MIB sweep, 4096-byte canary buffer, declared=8) found **zero**
over-writes. After the fix, the campaign reported `weak_overrun=0` — the two instruments agree.

Fixes:
1. Watermark measured against a **post-staging snapshot** (`g_snap`, taken at the end of
   `kfz_prefill`), so staging writes are invisible by construction and only kernel writes count.
2. Oracle measures the buffer the length argument actually bounds (`q = 2` for sysctl).

### 1c. FALSE POSITIVE — readout

`ksysfuzz hits` split the log with `omittingEmptySubsequences: false`, so an **empty** hits file
produced one empty row and announced **"1 records"**. Fixed to count non-empty rows only; it now
prints `ksysfuzz hits: 0 records (no hits)`.

### 1d. Corrected-campaign results (all negative, now trustworthy)

| phase  | calls | ok  | oob | weak_overrun |
|--------|-------|-----|-----|--------------|
| sysctl | 3072  | 182 | 0   | 0            |
| attr   | 1536  | 320 | 0   | 0            |
| proc   | 960   | 222 | 0   | **9 → investigated below** |

---

## Part 2 — The proc hits are REAL: `proc_info` sub-call 9 ignores `buffersize`

The corrected oracle flagged 9 hits, all `number=336(proc_info)`, all with `callnum=9`:

```
seq=665 OVER-DECLARED phase=5 number=336(proc_info) declared=16 wrote_max=464
        args=9,4a4,6,0,1042e8080,10,0,0
```

`proc_info(callnum, pid, flavor, arg, buffer, buffersize)` → args[5] was **16**, and the kernel
wrote to offset ~464.

### Reproduction, independently of the fuzzer

`libproc`'s `proc_pidinfo()` only ever issues `callnum=2`, so the campaign's `callnum=9` hits are
unreachable through it — that is why the earlier `leakhunt` probe (which used libproc) saw nothing.
Added a raw bridge (`spby_proc_info_raw`, syscall 336; mutating sub-calls 5/SETCONTROL and
7/TERMINATE deliberately excluded) and swept 9 callnums × 6 pids × 18 flavours × 3 sizes = 2916
calls:

```
procprobe: 2916 raw proc_info calls, 17 wrote past the declared size
  !!! callnum=9 pid=<self> flavor=0 declared=16 ret=0 firstPast=16 beyond=6c616a0000000000...
```

**Every one of the 17 hits is `callnum=9`; 15/17 are self-queries.** Repeatable: identical
parameters reproduce the over-write on every run.

### What the kernel actually does

| flavor | bytes written regardless of declared size |
|--------|-------------------------------------------|
| 0, 1   | 144                                       |
| 4      | 296                                       |
| 6      | 464                                       |

With `declared=16`, flavor 6 writes **448 bytes past** the authorised size and returns **0**.
The write is bounded and fixed per flavour (not attacker-length-controllable).

### Is it a disclosure? — No evidence

- Marker-provenance test (LeakHunt marker sprayed into kernel heap via xattr, then freed, then
  call): **marker absent** from the over-written tail in every case.
- **Zero canary bytes inside** the kernel-written tail — the kernel fully wrote every byte of it,
  so no uninitialised field in that range.
- A kernel-VA scan of the leaked tail found **no `0xffff…` addresses** — no KASLR-defeating leak.
- The data looks like small integers, timestamps/uniquifiers and zeros describing the *queried
  process* (we queried ourselves).

### Correction (verified against XNU): the size argument is *vestigial by design* — this is an ABI footgun, not an ignored validation

An earlier version of this report called this a "missing-size-validation bug". That framing is wrong,
and the XNU source settles it. The sub-call is **`PROC_INFO_CALL_PIDRUSAGE` (0x9)** —
`bsd/sys/proc_info_private.h:287` — and **Apple's own client passes 0 for the size**:

```c
// xnu-12377.121.6 libsyscall/wrappers/libproc/libproc.c:138
int
proc_pid_rusage(int pid, int flavor, rusage_info_t *buffer)
{
        return __proc_info(PROC_INFO_CALL_PIDRUSAGE, pid, flavor, 0, buffer, 0);
}
```

So the 6th argument is dead on this path in *both* builds by design, and Apple's own wrapper relies on
it being ignored. The kernel-side functions have no size parameter to validate at all —
`proc_pid_rusage(pid, flavor, buffer, retval)` and `proc_get_rusage(p, flavor, buffer, zombie)` take
none — so "the kernel drops the size" is the intended ABI, not a dropped check. Upstream never had a
size check to port.

**Revised severity: informational / API footgun.** The contract is that the caller must supply a buffer
of at least `flavor->size` bytes (sizes: 96/144/160/232/296/304/464 for flavours 0..6, identical in
both builds); a caller that assumes the size argument truncates gets its own memory scribbled on and
**nothing but its own** — the write target is the caller's buffer, so no boundary is crossed and there
is no disclosure of kernel memory (marker test: negative; kernel-VA scan: no hits).

This does *not* retract the earlier "NOT FIXED" result — all three builds still ignore the argument —
but it does reclassify what that fact means: **not a vulnerability Apple overlooked, just an ABI
without a size argument.** Recorded here so the finding is not re-inflated in future sessions.

- it fires only for the caller's own pid, so the disclosure is self-info;
- the over-write lands in the **caller's own** address space — the caller controls that memory
  anyway, so there is no privilege boundary crossed;
- no uninitialised memory and no kernel pointers were observed.

**Therefore: real, reproducible, app-reachable, but LOW severity and NOT a kernel read/write
primitive.** It is a robustness/validation bug, not a chain step. Recorded for completeness.

### Static confirmation: the size argument is never forwarded (24A446)

`proc_info`'s handler resolves from the live sy_call table at **`0xfffffff00a7ea2d4`** and dispatches
on the call number through a **compiler switch over a relative int32 jump table** (the pattern that
stride-based scans miss):

```
0xfffffff00a7ea338:  sub   w16, w8, #1               ; callnum - 1
0xfffffff00a7ea33c:  cmp   w16, #0x13                ; callnums 1..20
0xfffffff00a7ea340:  b.hi  0xfffffff00a7ea7f8        ; -> EINVAL (22)
0xfffffff00a7ea358:  ldrsw x16, [x17, x16, lsl #2]   ; table @ 0xfffffff00a7ea848
0xfffffff00a7ea360:  add   x16, x17, x16
0xfffffff00a7ea364:  br    x16
```

Resolved table (callnum -> handler VA, offsets relative to `0xfffffff00a7ea35c`):

| callnum | handler | callnum | handler |
|---|---|---|---|
| 1 | `0xfffffff00a7ea368` | 11 | `0xfffffff00a7ea454` |
| 2 | `0xfffffff00a7ea4e8` | 12 | `0xfffffff00a7ea558` |
| 3 | `0xfffffff00a7ea5ac` | 13 | `0xfffffff00a7ea4b4` |
| 4 | `0xfffffff00a7ea584` | 14 | `0xfffffff00a7ea7f8` (EINVAL stub) |
| 5 | `0xfffffff00a7ea484` | 15 | `0xfffffff00a7ea428` |
| 6 | `0xfffffff00a7ea524` | 16 | `0xfffffff00a7ea630` |
| 7 | `0xfffffff00a7ea5e0` | 17 | `0xfffffff00a7ea6a4` |
| 8 | `0xfffffff00a7ea604` | 18 | `0xfffffff00a7ea7ac` |
| **9** | **`0xfffffff00a7ea720`** | 19 | `0xfffffff00a7ea748` |
| 10 | `0xfffffff00a7ea6f0` | 20 | `0xfffffff00a7ea398` |

**Callnum 9 is a thunk that drops the size argument entirely:**

```
0xfffffff00a7ea720:  bti   j
0xfffffff00a7ea724:  mov   x0, x1        ; pid
0xfffffff00a7ea728:  mov   x1, x4        ; flavor
0xfffffff00a7ea72c:  mov   x2, x6        ; user buffer
                     ... epilogue (ldp/autibsp) ...
0xfffffff00a7ea744:  b     0xfffffff00a7ec664      ; real handler: (pid, flavor, buffer)
```

`w7` — the caller's `buffersize` — is **never forwarded**. The real handler then calls the worker at
`0xfffffff00a7566a4` with the user buffer and no length either:

```
0xfffffff00a7ec6d4:  mov   x0, x21
0xfffffff00a7ec6d8:  mov   x1, x22       ; flavor
0xfffffff00a7ec6dc:  mov   x2, x20       ; buffer   <- no size in sight
0xfffffff00a7ec6e0:  bl    0xfffffff00a7566a4
```

Contrast **callnum 18**, which *does* enforce its size exactly:

```
0xfffffff00a7ea7b8:  cbz   x6, <error>        ; buffer must be non-NULL
0xfffffff00a7ea7bc:  cmp   w7, #0x20          ; buffersize must be exactly 32
0xfffffff00a7ea7c0:  b.ne  <error>
```

So the kernel enforces the size contract on some sub-calls of this very syscall and silently drops
it on callnum 9. The static code matches the dynamic observation exactly (144/296/464 bytes written,
`ret = 0`).

### Verdict across builds: NOT FIXED

Resolved the callnum-9 thunk in every kernelcache we hold (via `lab/kc/sysent_locate.py`, which
finds the sysent table by shape rather than by the per-build VA):

| build | Darwin / xnu | proc_info handler | callnum-9 thunk | forwards `w7`? |
|---|---|---|---|---|
| **24A446** (27.0.1, device) | 27.0.0 / xnu-13432.2.10~2 | `0xfffffff00a7ea2d4` | `0xfffffff00a7ea720` | **NO** |
| **24B119** (27.2.0) | 27.2.0 / xnu-13432.42.3~28 | `0xfffffff00a82deac` | `0xfffffff00a82e2f8` | **NO** |
| **24C5037i** (27.3.0) | 27.3.0 / xnu-13432.60.57~17 | `0xfffffff00a90c410` | `0xfffffff00a90c85c` | **NO** |

All three thunks are the same three moves plus a tail branch — for example 27.3.0:

```
0xfffffff00a90c85c:  bti   j
0xfffffff00a90c860:  mov   x0, x1      ; pid
0xfffffff00a90c864:  mov   x1, x4      ; flavor
0xfffffff00a90c868:  mov   x2, x6      ; buffer
0xfffffff00a90c880:  b     0xfffffff00a90e7a0      ; no size
```

Contrast **callnum 1** in the same build, which *does* carry it — `mov x3, x7` — and **callnum 19**
(`mov x21, x7`). So the omission is specific to callnum 9, not a compiler pattern.

**Conclusion: the missing size validation is present and unchanged in 27.0.0, 27.2.0 and 27.3.0.**
It is not a bug Apple has fixed, and it is live on the target device. That does not raise its
severity — the impact analysis above stands (self-corruption plus self-info, no boundary crossed,
no kernel read/write) — but it does mean the finding is durable rather than already-remediated.

Note on citation hygiene: the comparison kernel we hold is **24B119 (iOS 27.2.0)**, not "24B156".
24B156 is the CoreGraphics DSO comparison build from the separate patch-status work; the kernel
comparison is 24B119. Keep them distinct.
