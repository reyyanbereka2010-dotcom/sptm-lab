# Condition (1) audit — typed container that keeps a pointer to a freed KT_DATA_ONLY object (iPhone17,5 / 24A446)


## 0. Scope, target, method

Condition (1) under test: a typed container object holds a pointer to a second typed object `P` with flags `KT_DATA_ONLY`; `P` is freed; the container's pointer field is **not** invalidated, so the container still names freed memory.

Labels used below, and never mixed:
- `[O]` observed in the named binary image at the named image VA.
- `[I]` inferred by the analyst; a hypothesis that the image does not by itself establish.
- `[M]` a claim about the running model/HW; none asserted in this note.

Target identity, checked before any analysis [O]:
```
$ ~/pwnenv/bin/python lab/kc/kcimage.py <kc>
iPhone17,5 (t8140) n_kexts=300 marker=com.apple.driver.AppleT8140
```
All addresses are image VAs (prefix `0x`), valid only for build 24A446. Instruction attribution uses exact `LC_FUNCTION_STARTS` (`funcstarts.decode`). Backward scans for `bti c`/`pacibsp` are **not** used for bounds; where a lab tool uses that heuristic it is called out in §4.

Vocabulary for the closing verdict: `kread backend` / `kwrite backend` = `NONE` unless a concrete read/write path is shown.

Candidates, in the order requested:
1. `site.sCSneCmd*` / `site.sCSneCmdInferenceCall` — `com.apple.driver.AppleH16ANEInterface`.
2. `site.sIOGPUUserEvents` — `com.apple.driver.IOGPUFamily`.
3. `site.toneMapLUT_t` — `com.apple.driver.AppleM2ScalerCSCDriver`.

## 1. Candidate 1 — AppleH16ANEInterface command objects (`sCSneCmd*`)

### 1.1 Pointee view is KT_DATA_ONLY (a) [O]

`kalloc_type_view` byte dump (`c1_views.py`, flags at `view+0x28`, size at `view+0x2c`):
```
=== sCSneCmdInferenceCall ===
  view 0xfffffff007ffaa30  name='site.sCSneCmdInferenceCall' flags=0x6c size=0x720  KT_DATA_ONLY=True
  view 0xfffffff008000870  name='site.sCSneCmdInferenceCall' flags=0x6c size=0x720  KT_DATA_ONLY=True
=== sCSneCmdProcedureCall ===
  view 0xfffffff007ffa770  ... flags=0x6c size=0xc60  KT_DATA_ONLY=True
  view 0xfffffff0080007f0  ... flags=0x6c size=0xc60  KT_DATA_ONLY=True
=== sCSneCmdProcedureCallWithCustomBarsFix ===
  view 0xfffffff007ffa730  ... flags=0x6c size=0x18a8 KT_DATA_ONLY=True
  view 0xfffffff0080007b0  ... flags=0x6c size=0x18a8 KT_DATA_ONLY=True
=== sCSneCmdProcedureCallWithSignalEvents ===
  view 0xfffffff007ffa6f0  ... flags=0x6c size=0x1a30 KT_DATA_ONLY=True
  view 0xfffffff008000770  ... flags=0x6c size=0x1a30 KT_DATA_ONLY=True
=== sCSneCmdInferenceCallProperty ===
  view 0xfffffff007ffaa70  ... flags=0x6c size=0x37f8 KT_DATA_ONLY=True
  view 0xfffffff008000830  ... flags=0x6c size=0x37f8 KT_DATA_ONLY=True
```
`flags = 0x6c` → bit 3 (`KT_DATA_ONLY`) set, bit 4 (`KT_VM`) clear, on every view [O]. Each type has two sibling view entries (an alloc-route VA in the `0x7ffa…` region and a free-route VA in the `0x8000…` region); both carry the same flags [O].

### 1.2 Every alloc + free of the pointee (b) [O]

Allocation route, one site per type (`c1_refs.py` view-reference census, wrapper resolved to the ALLOC stub `0xd…657c0`):
```
0xfffffff008c549f0  adrp x0,#0x7ffa000 ; add x0,#0xa30   (view 0x7ffaa30, sCSneCmdInferenceCall)  -> ALLOC
0xfffffff008c466ec  (view 0x7ffaa6f0, sCSneCmdProcedureCallWithSignalEvents)                       -> ALLOC
0xfffffff008c54a7c  (view 0x7ffaa70, sCSneCmdInferenceCallProperty)                                -> ALLOC
```
Free route: the command objects are freed by two destructors and by the owning-context teardown. The teardown at `0xd48218` drains three parallel arrays:
```
0xfffffff008d48270  adrp x20,#0x8000000 ; add x20,#0x870   (view 0x8000870 = InferenceCall free-view)
0xfffffff008d48278  adrp x21,#0x8000000 ; add x21,#0x830   (view 0x8000830 = InferenceCallProperty free-view)
0xfffffff008d48280  adrp x22,#0x8008000 ; add x22,#0xc70   (view 0x8008c70 = third-slot free-view)
```
and the two destructors at `0xd46e04` / `0xd64b7c` free the `+0x98` sub-command, selecting the free view by flags bit 2 (`0xd46f4c..`):
```
0xfffffff008d46f4c  adrp x9,#0x8000000 ; add x9,#0x7b0    (view 0x80007b0 = CustomBarsFix free-view)
0xfffffff008d46f54  adrp x10,#0x8000000 ; add x10,#0x7f0   (view 0x80007f0 = ProcedureCall free-view)
0xfffffff008d46f5c  tst w8,#2 ; csel x0,x10,x9,eq        (bit2 clear -> 0x80007f0, else 0x80007b0)
0xfffffff008d46f6c  adrp x0,#0x8000000 ; add x0,#0x770    (view 0x8000770 = SignalEvents free-view)
0xfffffff008d46f74  bl #0xfffffff008d65730                (FREE stub)
```
Free stub `0xd65730` resolves to the kalloc-type free implementation `0xfffffff00abe8414` [O]. The array installer at `0xd481a0` is the single store site into the owning context (see §1.3).

### 1.3 Does a stored pointer survive the free? (c) [O] no

Installer — the only place the freshly allocated objects are published into the owning context (single call site confirmed by `c1_instcallers.py`: `bl -> 0xfffffff008d481a0` only at `0xfffffff008c5704c`):
```
0xfffffff008d481a0  bti c
0xfffffff008d481a4  mov w8,#0x4268 ; add x8,x0,x8        (array base this+0x4268)
0xfffffff008d481ac  ubfiz x9,x1,#3,#0x20                 (index*8)
0xfffffff008d481b0  cmp  x9, w9, sxtw
0xfffffff008d481b4  add  x10,x8,w9,sxtw
0xfffffff008d481b8  add  x16,x8,x9
0xfffffff008d481bc  movk x16,#0x2bad, lsl #48            (OOB poison 0x2bad…)
0xfffffff008d481c0  csel x10,x10,x16,eq
0xfffffff008d481fc  str  x2,[x10]                        (store cmd ptr #1 -> this+0x4268[i])
0xfffffff008d48200  str  x3,[x11]                        (store cmd ptr #2 -> this+0x4228[i])
0xfffffff008d48204  str  x4,[x12]                        (store cmd ptr #3 -> this+0x4248[i])
```
Bounded write with an out-of-range poison [O]. Teardown `0xd48218` iterates the set bits of the mask at `this+0x4288` and, for every slot, zeroes **before and after** the free:
```
0xfffffff008d48288  ldr  x1,[x24,w26,uxtw #3]            (slot this+0x4268[i])
0xfffffff008d48290  ldr  x8,[x25,w26,uxtw #3]            (slot this+0x4228[i])
0xfffffff008d48298  ldr  x1,[x27,w26,uxtw #3]            (slot this+0x4248[i])
0xfffffff008d482ac  str  xzr,[x27,w26,uxtw #3]           (zero slot  +0x4248 BEFORE free)
0xfffffff008d482b4  bl   #0xfffffff008d65740             (FREE)
0xfffffff008d482b8  str  xzr,[x27,w26,uxtw #3]           (zero slot  +0x4248 AFTER free)
0xfffffff008d482c0  str  xzr,[x25,w26,uxtw #3]           (zero slot  +0x4228 BEFORE free)
0xfffffff008d482cc  bl   #0xfffffff008d65730             (FREE)
0xfffffff008d482d0  str  xzr,[x25,w26,uxtw #3]           (zero slot  +0x4228 AFTER free)
0xfffffff008d482dc  str  xzr,[x24,w26,uxtw #3]           (zero slot  +0x4268 BEFORE free)
0xfffffff008d482e4  bl   #0xfffffff008d65730             (FREE)
0xfffffff008d482e8  str  xzr,[x24,w26,uxtw #3]           (zero slot  +0x4268 AFTER free)
0xfffffff008d482ec  str  wzr,[x19,#0xa0]                 (clear live-command count)
```
Destructor `0xd46e04` does the same for the `+0x98` sub-command pointer:
```
0xfffffff008d46f38  ldr  x1,[x19,#0x98]                  (sub-command pointer)
0xfffffff008d46f48  str  xzr,[x19,#0x98]                 (zero BEFORE free; both branches)
0xfffffff008d46f74  bl   #0xfffffff008d65730             (FREE)
0xfffffff008d46f78  str  xzr,[x19,#0x98]                 (zero AFTER free)
0xfffffff008d46f7c  str  wzr,[x19,#0xa0]                 (clear count)
0xfffffff008d46f80  ldr  x0,[x19,#0xa8]                  (second owned buffer)
0xfffffff008d46f8c  bl   #0xfffffff008d65720             (FREE, distinct stub)
0xfffffff008d46f90  str  xzr,[x19,#0xa8]                 (zero that field too)
```
The second destructor `0xd64b7c` repeats this with the same three views (`0xd64c98`, `0xd64cb8`, `0xd64cd8…`) [O].

Every source field that ever held a pointee pointer is written `xzr` on both sides of the free, and the count at `+0xa0` is cleared. There is no field that still names the freed object after `0xd48218` returns.

**Verdict 1: `[O]` bounded negative.** No stored pointer to a freed `sCSneCmd*` survives; condition (1) does not hold on this candidate.

### 1.4 Dereferences through the pointer (d) [O]

The `+0x98` sub-command is dereferenced only while live (fields `+0xff0`, `+0x2710`, `+0x4218` etc. appear in the factory), and the pointer fields are cleared at teardown; there is no code path that loads a freed `sCSneCmd*` back out of the context. The array index is bounds-checked at publish time, so a duplicate slot cannot arise from a partial write [O].

## 2. Candidate 2 — IOGPUFamily `sIOGPUUserEvents`

### 2.1 Pointee view is KT_DATA_ONLY (a) [O]
```
view 0xfffffff0082a1478  name='site.sIOGPUUserEvents' flags=0x6c size=0x80 KT_DATA_ONLY=True
view 0xfffffff0082a14b8  name='site.sIOGPUUserEvents' flags=0x6c size=0x80 KT_DATA_ONLY=True
```
Same `0x6c` flags as candidate 1 [O].

### 2.2 Alloc + free (b) [O]

Alloc — a setup method (`0xa0581fc`) stores the new object into the container at `this+0x58`:
```
0xfffffff00a058240  adrp x0,#0x82a1000 ; add x0,#0x4b8   (view 0x82a14b8)  -> ALLOC
0xfffffff00a058248  bl   #0xfffffff00a0876a0            (ALLOC stub)
0xfffffff00a05824c  str  x0,[x19,#0x58]                  (container field = this+0x58)
```
Free — destructor `0xa055c38`:
```
0xfffffff00a055eb8  ldr  x1,[x19,#0x58]                  (container field)
0xfffffff00a055ebc  cbz  x1,#0xfffffff00a055ed4
0xfffffff00a055ec0  str  xzr,[x19,#0x58]                 (zero BEFORE free)
0xfffffff00a055ec4  adrp x0,#0x82a1000 ; add x0,#0x478   (view 0x82a1478)  -> FREE
0xfffffff00a055ecc  bl   #0xfffffff00a0875e0            (FREE stub)
0xfffffff00a055ed0  str  xzr,[x19,#0x58]                 (zero AFTER free)
```
Census (`c1_refs.py`): `view 0x82a1478 site 0xa055ec4 -> FREE`, `view 0x82a14b8 site 0xa058240 -> ALLOC`; free stub `0xa0875e0` resolves to the kfree implementation [O].

### 2.3 Does a stored pointer survive? (c) [O] no

The container's only field for this object is `this+0x58`, and it is zeroed on both sides of the free (§2.2). After `0xa055c38` returns, `[this+0x58] == 0`.

**Verdict 2: `[O]` bounded negative.**

### 2.4 Dereferences through the pointer (d) [O]

The object is reached solely via `[this+0x58]` while live; because that field is cleared before and after the free, no post-free dereference exists in this container [O].

## 3. Candidate 3 — AppleM2ScalerCSCDriver `toneMapLUT_t`

### 3.1 Pointee view is KT_DATA_ONLY (a) [O]
```
view 0xfffffff0080ad7e8  name='site.toneMapLUT_t' flags=0x6c size=0x2010 KT_DATA_ONLY=True
view 0xfffffff0080ad828  name='site.toneMapLUT_t' flags=0x6c size=0x2010 KT_DATA_ONLY=True
```

### 3.2 Alloc + free (b) [O]

One function `0x9129574` (bounds from `funcstarts`) both allocates and frees the LUT as a local temporary:
```
0xfffffff0091295b4  adrp x0,#0x80ad000 ; add x0,#0x7e8   (view 0x80ad7e8)  -> ALLOC
0xfffffff0091295bc  bl   #0xfffffff009192aa8            (ALLOC stub)
0xfffffff0091295c0  mov  x19,x0                          (x19 = toneMapLUT_t, function-local)
0xfffffff0091295c8  add  x23,x0,#0x804                   (LUT half at +0x804)
   ... build 0x200-entry LUT (loop 0x91295e0..0x9129628) ...
0xfffffff0091296ec  mov  x4,x19                          (LUT handed to HW method as arg)
0xfffffff0091296fc  blraa x8,x16                         (method slot +0xa8)
0xfffffff0091296f8  ... second blraa (slot +0xa8), tail
0xfffffff009129738  adrp x0,#0x80ad000 ; add x0,#0x828   (view 0x80ad828)  -> FREE
0xfffffff009129740  mov  x1,x19                          (free the LUT)
0xfffffff009129744  bl   #0xfffffff0091929f8            (FREE stub)
0xfffffff009129748  ldr  x8,[sp,#0x18]                    (stack canary check)
0xfffffff00912977c  retab
```
The LUT buffer is consumed by the hardware-programming methods and then freed at function tail [O]. The pointer `x19` is never stored into the owner container: the only stores into the owner are method arguments/`x20`, and no `str x19,[…]` occurs between the alloc and the free.

### 3.3 Does a stored pointer survive? (c) [O] no (in this function)

Within `0x9129574`, `x19` is a pure local temp; the free is the routine cleanup, and `x19` is not published into any typed field before the free. There is no zeroing to observe because there is nothing to zero.

**Verdict 3: `[O]` bounded negative for the container-retains-pointer test in `0x9129574`.**

One residual `[I]` lead, not an observed retention: the LUT is passed as the fourth argument (`x4 = x19`) into the HW dispatch method at slot `+0xa8` (`0x91296ec`/`0x91297?`). Whether **that** callee stashes the pointer is a property of a different function not analysed here; nothing in this image shows it does, and the object is freed immediately after the last such call returns.

### 3.4 Dereferences through the pointer (d) [O]

Reads/writes of the LUT (`[x19,#0x800]`, `[x23,x22,lsl#2]`, `[x19,x22,lsl#2]`) all occur before `0x9129738` [O]. No post-free load of `x19` occurs in this function.

## 4. Tool notes and limits

- `pb_uaf_sweep.analyze()` was run over the FREE sites. It returns `NO_PTR_SRC` / `NO_CALL` for every candidate site [O]:
```
sCSneCmdProcedureCallWithSignalEvents[destructor]  view=0xfffffff008000770 -> NO_PTR_SRC
sCSneCmdProcedureCall[destructor]                  view=0xfffffff0080007f0 -> NO_CALL (call >6 ins after adrp)
sCSneCmdInferenceCall[array teardown]              view=0xfffffff008000870 -> NO_CALL (call >6 ins after adrp)
sCSneCmdInferenceCallProperty[array teardown]      view=0xfffffff008000830 -> NO_CALL (call >6 ins after adrp)
sIOGPUUserEvents[destructor]                       view=0xfffffff0082a1478 -> NO_PTR_SRC
toneMapLUT_t[local temp]                           view=0xfffffff0080ad828 -> NO_PTR_SRC
```
  Two reproducible limitations, not findings about the target:
  1. The 6-instruction call window misses sites where a `csel`/branch separates the `adrp`+`add` from the free call (the ANE teardown loop). Hand-read in §1.3/§3.2.
  2. On the IOGPU site the alias pass (`build_aliases`) union-finds `x1` into `x8`'s class (the `add x0,x0,#0x478` at `0xa055ec8`), so `src_field` returns `None` and the tool prints `NO_PTR_SRC`; the manual read at `0xa055eb8` clearly shows `ldr x1,[x19,#0x58] / str xzr,[x19,#0x58] / bl free`. Treat `NO_PTR_SRC` from this tool as **unresolved**, not as "no pointer source".
- `pb_uaf_sweep.func_bounds` uses a backward `pacibsp` scan. On these sites it lands 4 bytes after the true `LC_FUNCTION_STARTS` start (`0xa055c3c` vs `0xa055c38`), i.e. equivalent here, but the heuristic is not authoritative; all function bounds in this note come from `funcstarts`.
- Host-only. No device contact, no target write, no download. Every claim is `[O]` in the named image or explicitly `[I]`.

## 5. Verdict summary

| # | Candidate / owner | Pointee view (KT_DATA_ONLY) | Field that holds the ptr | Zeroed before+after free | Verdict |
|---|---|---|---|---|---|
| 1 | `sCSneCmdInferenceCall` + `sCSneCmdProcedureCall` family / AppleH16ANEInterface | `0x7ffaa30`+`0x8000870` (0x720), etc. | `this+0x4268/0x4228/0x4248[i]`, `this+0x98` | yes | `[O]` bounded negative |
| 2 | `sIOGPUUserEvents` / IOGPUFamily | `0x82a1478`+`0x82a14b8` (0x80) | `this+0x58` | yes | `[O]` bounded negative |
| 3 | `toneMapLUT_t` / AppleM2ScalerCSCDriver | `0x80ad7e8`+`0x80ad828` (0x2010) | none (function-local `x19`) | n/a | `[O]` bounded negative |

- `kread backend: NONE` — no surviving pointer to a freed KT_DATA_ONLY object in the three candidates.
- `kwrite backend: NONE` — same.
- The only open lead is the M2Scaler HW-dispatch argument `x4 = x19` (`[I]`), which requires analysing the slot-`+0xa8` callee, not this container.

## 6. Next concrete step

Disassemble the M2Scaler HW-dispatch method reached via `[x21+0x10]+0x90`/`+0xa8` at `0x9129668`–`0x9129734` and check whether it stores its `x4` (the `toneMapLUT_t`) into a member before `0x9129574` frees it; if it does and does not clear it, that is the first genuine condition-(1) instance among the three candidates.
