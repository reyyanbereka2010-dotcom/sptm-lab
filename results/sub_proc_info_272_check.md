# proc_info (syscall 336, callnum=9) — is there a buffersize fix in iOS 27.2.1 (24B156)?

**Date:** 2026-11-27
**Verdict: NOT-FIXED** — the 6th argument (`buffersize`) is not consulted anywhere on the
callnum==9 path in **either** build. The entire execution chain is instruction-identical
between 24A446 and 24B156 modulo relocated addresses/tables; no size comparison, clamp,
or new helper call was added.

---

## 1. Kernels used

| tag | path | build | version string (from the binary) | sha256 |
|---|---|---|---|---|
| **A** | `lab/kc/kernel-24A446.decompressed` (symlink → `~/sptm-resources/lab/kc/kernel-24A446.decompressed`) | iOS 27.0.1 **24A446** | `Darwin Kernel Version 27.0.0: ... root:xnu-13432.2.10~2/RELEASE_ARM64_T8110` | `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71` |
| **B** | `.analysis/27.2.1_24B156/kernel-24B156.decompressed` | iOS 27.2.1 **24B156** | `Darwin Kernel Version 27.2.0: ... root:xnu-13432.42.3~28/RELEASE_ARM64_T8110` | `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4` |

(No `kernel-24B156.decompressed` exists under `~/sptm-resources/lab/kc/`; the 24B156 kernel
only exists in `.analysis/27.2.1_24B156/`. `kernel-24B119.decompressed` also exists but is the
27.2 release build — 24B156 was used as requested.)

## 2. Handler resolution (sy_call fixup corrected)

Both kernels are arm64e filesets with the core kernel stripped (`nsyms=0`). Table walk uses
the corrected fixup (NOT the wrong `low32` claim in `syscall_surface.py`'s docstring):

```
handler_VA = 0xfffffff007004000 + (qword & 0xffffffff)      # both builds (delta VA-fileoff = 0xfffffff007004000)
```

- **A:** sysent table VA `0xfffffff007c252d0` (fileoff `0xc212d0`), slot 336 = `+336*24`.
  `qword=0x8010bcad037e62d4` → low32 `0x37e62d4` → **handler VA `0xfffffff00a7ea2d4`**.
  `packed(+0x10)=0x001c000600000001` → narg=6, arg_bytes=28, flags=1.
  `kernel-24A446.decompressed.symbols.json` names `0xfffffff00a7ea2d4` = **`proc_info`**.
- **B:** the table MOVED — fileoff `0xc212d0` in B is not the table. It was relocated by
  cross-build content matching of the `+0x10` packed column (narg/arg_bytes/flags): the
  sysent table sits at fileoff **`0xc2d3c8`** → VA **`0xfffffff007c313c8`** (in
  `com.apple.kernel`/`__DATA_CONST`), with **560/560** consecutive entries (0..559) matching
  A's packed column exactly. Slot 336: `qword=0x8010bcad03829eac` → low32 `0x3829eac` →
  **handler VA `0xfffffff00a82deac`** (== 0xfffffff007004000 + 0x3829eac); packed field
  identical (`0x001c000600000001`).
- Both handler VAs verified as true `LC_FUNCTION_STARTS` function starts, prologue `pacibsp`.

## 3. The callnum==9 path, layer by layer (A vs B)

Callnum 9 = `PROC_INFO_CALL_PIDRUSAGE` (cross-referenced with the local XNU source:
`bsd/sys/proc_info_private.h` `#define PROC_INFO_CALL_PIDRUSAGE 0x9`). Every layer below was
disassembled fully and compared with a normalized instruction diff (only PC-relative operands
masked; non-branch immediates compared literally).

### Layer 1 — `proc_info` syscall wrapper (17 insns; strictly identical)

```
A 0xfffffff00a7ea2e4:  ldr  w0, [x1]          ; callnum
A 0xfffffff00a7ea2e8:  ldr  w8, [x1, #8]      ; pid
A 0xfffffff00a7ea2ec:  ldr  w4, [x1, #0x10]   ; flavor
A 0xfffffff00a7ea2f0:  ldp  x5, x6, [x1, #0x18] ; arg, buffer
A 0xfffffff00a7ea2f4:  ldr  w7, [x1, #0x28]   ; buffersize  <-- loaded, then...
A 0xfffffff00a7ea308:  bl   #0xfffffff00a7ea318

B 0xfffffff00a82debc:  ldr  w0, [x1]
B 0xfffffff00a82dec0:  ldr  w8, [x1, #8]
B 0xfffffff00a82dec4:  ldr  w4, [x1, #0x10]
B 0xfffffff00a82dec8:  ldp  x5, x6, [x1, #0x18]
B 0xfffffff00a82decc:  ldr  w7, [x1, #0x28]   ; same load
B 0xfffffff00a82dee0:  bl   #0xfffffff00a82def0
```

### Layer 2 — dispatcher (`proc_info_internal`): 332 insns; identical except 9 relocations

```
A 0xfffffff00a7ea338:  sub  w16, w8, #1
A 0xfffffff00a7ea33c:  cmp  w16, #0x13          ; callnum must be 1..20
A 0xfffffff00a7ea340:  b.hi #0xfffffff00a7ea7f8 ; else EINVAL (mov w0,#0x16)
A 0xfffffff00a7ea350:  adrp x17, #0xfffffff00a7ea000
A 0xfffffff00a7ea354:  add  x17, x17, #0x848    ; jump table @ 0xfffffff00a7ea848
A 0xfffffff00a7ea358:  ldrsw x16, [x17, x16, lsl #2]
A 0xfffffff00a7ea35c:  adr  x17, #0xfffffff00a7ea35c
A 0xfffffff00a7ea360:  add  x16, x17, x16
A 0xfffffff00a7ea364:  br   x16

B 0xfffffff00a82df10:  sub  w16, w8, #1
B 0xfffffff00a82df14:  cmp  w16, #0x13          ; same range check
B 0xfffffff00a82df18:  b.hi #0xfffffff00a82e3d0 ; same EINVAL
B 0xfffffff00a82df28:  adrp x17, #0xfffffff00a82e000
B 0xfffffff00a82df2c:  add  x17, x17, #0x420    ; jump table @ 0xfffffff00a82e420
B 0xfffffff00a82df34:  adr  x17, #0xfffffff00a82df34
B 0xfffffff00a82df3c:  br   x16
```

Jump table decoded in full for both: all 20 callnums map to the same semantic cases.
**callnum 9 is still present and not renumbered** (A → `0xfffffff00a7ea720`, B → `0xfffffff00a82e2f8`).
Strict diff over the whole 332-insn function: exactly 9 differing lines, all data-layout
relocations in **other** case bodies (cases 16, 19, 20) and the jump-table base — e.g.
`ldr x8,[x8,#0xf10]` (A) vs `[x8,#0x58]` (B), `add x1,x1,#0x9b0` vs `#0xe84` (global variable
offsets, build-specific), **zero differences inside the callnum==9 stub region.**

### Layer 3 — case-9 stub (10 insns; byte-identical instructions in both)

```
A 0xfffffff00a7ea720:  bti   j
A 0xfffffff00a7ea724:  mov   x0, x1        ; pid
A 0xfffffff00a7ea728:  mov   x1, x4        ; flavor
A 0xfffffff00a7ea72c:  mov   x2, x6        ; buffer
A 0xfffffff00a7ea730:  ldp   x29, x30, [sp, #0x80]
...frame teardown...
A 0xfffffff00a7ea744:  b     #0xfffffff00a7ec664   ; tail-call worker(pid, flavor, buffer)

B 0xfffffff00a82e2f8:  bti   j
B 0xfffffff00a82e2fc:  mov   x0, x1
B 0xfffffff00a82e300:  mov   x1, x4
B 0xfffffff00a82e304:  mov   x2, x6
...
B 0xfffffff00a82e31c:  b     #0xfffffff00a83023c
```

**The stub forwards only 3 arguments — `x7` (buffersize) is never referenced.** Contrast the
neighboring callnum 10 (PIDORIGINATORINFO) stub, which does `mov x3, x7` — i.e. only callnums
whose workers accept a size get it. Same contrast in both builds.

### Layer 4 — worker `proc_pid_rusage` (44 insns; strictly identical)

```
A 0xfffffff00a7ec664 ...  (x23=pid, x22=flavor, x20=buffer)
A 0xfffffff00a7ec6a8:  mov  x0, x21
A 0xfffffff00a7ec6ac:  mov  w1, #9            ; PROC_INFO_CALL_PIDRUSAGE
A 0xfffffff00a7ec6b0:  mov  x2, x22           ; flavor
A 0xfffffff00a7ec6b8:  bl   #0xfffffff00a7ed178   ; proc_security_policy
A 0xfffffff00a7ec6dc:  mov  x2, x20           ; buffer
A 0xfffffff00a7ec6e0:  bl   #0xfffffff00a7566a4   ; proc_get_rusage(p, flavor, buffer)

B 0xfffffff00a83023c ...  (identical, calls B-side targets 0xfffffff00a830d50 / 0xfffffff00a799cf4)
```

No size parameter in the signature it uses: `(pid, flavor, buffer)`.

### Layer 5 — leaf `proc_get_rusage` (56 insns; identical except size-table base)

```
A 0xfffffff00a7566cc:  cmp  w1, #6                 ; flavor <= 6, else EINVAL
A 0xfffffff00a7566d0:  b.hi #0xfffffff00a756724
A 0xfffffff00a7566d4:  adrp x8, #0xfffffff007027000
A 0xfffffff00a7566d8:  add  x8, x8, #0x7c8         ; size table @ 0xfffffff0070277c8
A 0xfffffff00a7566dc:  ldr  x19, [x8, w1, uxtw #3] ; size = table[flavor]
A 0xfffffff00a756700:  add  x0, x8, #0x90          ; p_ru path
A 0xfffffff00a756708:  mov  x2, x19
A 0xfffffff00a756720:  b    #0xfffffff00a3ada3c    ; copyout(..., buffer, size)
...gather path... 0xfffffff00a756750: bl #0xfffffff00a3ada3c ; copyout(stack buf, buffer, size)

B 0xfffffff00a799d1c:  cmp  w1, #6                 ; same bound
B 0xfffffff00a799d20:  b.hi #0xfffffff00a799d74
B 0xfffffff00a799d24:  adrp x8, #0xfffffff007027000
B 0xfffffff00a799d28:  add  x8, x8, #0x890         ; size table @ 0xfffffff007027890 (relocated)
B 0xfffffff00a799d2c:  ldr  x19, [x8, w1, uxtw #3]
B 0xfffffff00a799d50:  add  x0, x8, #0x90
B 0xfffffff00a799d58:  mov  x2, x19
B 0xfffffff00a799d70:  b    #0xfffffff00a3ee690     ; copyout
```

The 56-instruction functions are identical; the ONLY strict diff is the size-table base
(`#0x7c8` vs `#0x890`, a data relocation).

**Size table contents (identical in both builds):**

```
flavor:      0     1     2     3     4     5     6
A 0xfffffff0070277c8: 0x60  0x90  0xa0  0xe8  0x128 0x130 0x1d0  = 96/144/160/232/296/304/464
B 0xfffffff007027890: 0x60  0x90  0xa0  0xe8  0x128 0x130 0x1d0  = 96/144/160/232/296/304/464
```

The write size is strictly `table[flavor]`; there is no comparison of any value from the
syscall arguments against these constants anywhere in the path.

## 4. What was searched / compared (completeness of the negative)

1. **Sysent slot 336 raw fields** — resolved handler in both; narg=6/arg_bytes=28/flags=1 identical.
2. **Full `proc_info` wrapper** (17 insns) — strictly identical.
3. **Full dispatcher `proc_info_internal`** (332 insns, incl. all 20 case stubs and both jump
   tables) — 9 diffs total, all global/table relocations outside the callnum-9 region; callnum 9
   mapping verified present and unchanged.
4. **callnum==9 case stub** — instruction-identical; forwards only (pid, flavor, buffer).
5. **Worker `proc_pid_rusage`** (44 insns) — strictly identical.
6. **Leaf `proc_get_rusage`** (56 insns) — identical modulo size-table base address; both tables equal.
7. **x7 (buffersize) usage census** across the whole dispatcher: `x7`/`w7` is referenced only by
   the case stubs that legitimately take a size (callnums 1,2,3,4,5,6,10,11,12,13,15,17,18,19,20)
   — **never by case 9**, in either build.
8. **Entry-336 argument munger** (32-bit compat; `sy_arg_munge` column, unique per entry in both
   builds): disassembled both — logic byte-identical (same 32→64-bit arg spread, same layout).
9. **`copyout` callee** (A `0xfffffff00a3ada3c` / B `0xfffffff00a3ee690`): same routine shape in
   both; it bounds only against the *size it is told* (e.g. `cmp x19,#0x4000000; b.hi`), so it
   cannot know the caller's declared 16-byte buffer in either build.
10. **Cross-check against local XNU source** (`~/sptm-resources/lab/tmp_work/xnu-main`):
    `proc_info_private.h: #define PROC_INFO_CALL_PIDRUSAGE 0x9`; `kern/proc_info.c`:
    `case PROC_INFO_CALL_PIDRUSAGE: return proc_pid_rusage(pid, flavor, buffer, retval);` —
    the function signature has **no buffersize parameter**, and `kern_resource.c: proc_get_rusage(p, flavor, buffer, zombie)`
    copyouts `sizeof(struct rusage_info_v{0..6})` with no size check. I.e. the absent
    validation is the upstream design, unchanged in the 27.2.1 binary.

## 5. Notes / premise reconciliation

- Visiting the premise's numbers against the binary size table: flavors 1/4/6 → 144/296/464 bytes
  match the observed device behavior exactly; the premise's "flavor 0 and 1 → 144" is nearly right —
  the 24A446 binary table value for flavor 0 is **0x60 = 96**, flavor 1 is 144. Either the device
  probe's flavor-0 run actually carried flavor 1, or the note collapsed the range. This does not
  affect the verdict. (The observed "up to 448 bytes past a 16-byte buffer" = 464-16 is exactly
  flavor 6 = 0x1d0.)
- The bug shape is thus structural, not accidental: `proc_pid_rusage` has never had a size
  parameter; the syscall's 6th arg is dead for callnum 9 in both builds. Any fix would have to
  change the plumbing (e.g. `mov x3, x7` in the case stub + a check before copyout) — no such
  change exists in 24B156.
- Tooling produced for this check (kept in repo): `lab/kc/syscall336_resolve.py`,
  `lab/kc/proc_info_dispatch.py`, `lab/kc/worker_compare.py`, `lab/kc/getrusage_compare.py`,
  `lab/kc/final_chain_check.py`, `lab/kc/strict_chain_diff.py`, `lab/kc/strict_chain_diff2.py`,
  `lab/kc/locate_table_b.py`, `lab/kc/validate_table_b.py`, `lab/kc/munger336_check.py`,
  `lab/kc/munger_copyout_check.py`, `lab/kc/probe_slot336.py`, `lab/kc/dump_table_a.py`.
  Full disassembly dumps: `/tmp/proc_info_{A_24A446,B_24B156}.txt`, `/tmp/worker_*.txt`,
  `/tmp/getrusage_*.txt`.

## 6. Verdict

**NOT-FIXED.** In 24B156 (iOS 27.2.1, xnu-13432.42.3~28) the callnum==9 path of syscall 336 is
instruction-for-instruction the same as 24A446 (xnu-13432.2.10~2) modulo relocated addresses:
the syscall's `buffersize` argument is loaded once in the wrapper and never forwarded into the
PIDRUSAGE path; the write size remains `table[flavor]` ∈ {96,144,160,232,296,304,464} with no
comparison against any caller-supplied value, no clamp, and no new helper call. Apple has not
added a size check for this sub-call through 27.2.1.
