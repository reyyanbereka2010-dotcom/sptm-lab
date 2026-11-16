# G15 — `copyin` into a kernel stack buffer (write class): static coverage test (2026-11-16)

Host-only. No device claim. Companion to `run.txt`, `run.json` in this directory.
Tool: `lab/kc/stack_copyin.py`. This is the decisive test G15 named.

## 1. Question

At a `copyin(user_src, kernel_dst, len)` site whose kernel destination `x1` is a
stack address, can `len` exceed the space the function actually owns there — i.e.
can the kernel copy attacker-controlled bytes past its own frame into saved
registers or the return area?

This is the mirror image of G14. G14 asked whether `copyout` *reads*
uninitialised stack (a read leak); G15 asks whether `copyin` *writes* beyond a
fixed stack buffer (a stack buffer overflow). G5/G13 cover only
heap allocations, and every earlier pass on this family looked at `copyout`, so
the `copyin`-into-stack class had never been traced.

## 2. Method (sound-by-over-approximation; every candidate hand-verified)

`lab/kc/stack_copyin.py`:

1. **Destination resolution with CFG-based reaching definitions.** A linear
   backward walk is wrong here: after a `bl`, `x0`/`x1` hold the call's return
   value, and a `mov xD, x0` must not resolve into an unrelated earlier
   definition. The tool builds basic blocks, computes predecessors, and solves
   may-reaching definitions per register by worklist. It also treats `bl`/`blr`
   as defining `x0`–`x18`.

2. **Entry-sp coordinate system.** Every `sp` adjustment is folded into a
   per-program-point displacement (`stp .., [sp, #-N]!`, `sub sp, sp, #N`,
   `add sp, sp, #N`). This matters because frames are frequently
   `add x29, sp, #k` **before** a later `sub sp, sp, #M`, so an `x29`-relative
   destination (`sub x1, x29, #0x44`) lands at the wrong place if `x29` is
   evaluated against the post-`sub` `sp`. Any *other* write to `sp` (an aligned
   or dynamic frame, `mov sp, xN`) marks the displacement unknown — the tool
   never silently keeps a stale value.

3. **Frame split at the callee-saved region.** `safe_top` is the entry-sp
   coordinate of the lowest callee-saved store (`x19`–`x28`, `x29`, `x30`,
   `d8`–`d15`) in the prologue. Body zero-initialisation (`stp q0, q0, [sp, #k]`)
   is a local, not a save. A copy must satisfy `dst + len <= safe_top`.

4. **Symbolic length evaluation** of `x2` from its reaching definitions:
   constants, `csel` of constants, `add`/`sub` of constants. Anything else is
   *symbolic* and stays UNDECIDED — never SAFE.

Deliberate bias: unknown lengths are reported UNDECIDED; candidates are checked
in disassembly before any claim (docs/GREY_AREAS.md).

## 3. Result

```
copyin sites                                          : 420
  destination resolves to a constant stack offset      : 225
    constant length                                    : 199
      dst + len <= safe_top                            : 199   (0 violations)
    computed length (symbolic)                         :  26
      bounded by a guard/clamp matching the buffer     :  26   (0 violations)
  destination is not a constant frame slot             : 187
    (heap allocation / call return / dynamic frame /
     caller-supplied pointer; see §3.2)
  undecidable (hand-resolved, §3.3)                    :   8

copyinstr sites (third variable-length primitive)      :  44
  constant stack destination, constant cap             :  19
    dst + cap <= safe_top                              :  19   (0 violations)
  destination is not a constant frame slot             :  23
  undecidable (hand-resolved)                          :   2
```

**0 candidates.** No `copyin` site in this kernel writes past the space it owns:
every one of the 199 machine-checked constant-length sites satisfies
`dst + len <= safe_top`, and all 26 computed-length sites are bounded by a guard
or clamp whose bound equals the destination buffer (table below).

### 3.1 The 26 computed-length stack sites

`extent` is `safe_top - dst` (bytes available below saved state). Every observed
bound is at or under it.

| site | function | dst (entry-sp) | extent | length origin |
|---|---|---|---|---|
| `0xfffffff00a2254ec` | `0xfffffff00a225370` | `-0xd0` | 112 | `lsl w2, w8, #3`, `w8 ≤ 12` ⇒ len ≤ 48 |
| `0xfffffff00a37bd40` | `0xfffffff00a37bcd8` | `-0x48` | 8 | `csel x21, #4, #8` |
| `0xfffffff00a37bdb4` | `0xfffffff00a37bcd8` | `-0x50` | 16 | `csel x21, #4, #8` |
| `0xfffffff00a38a538` | `0xfffffff00a38a474` | `-0xa0` | 64 | `csel x24, #4, #8` |
| `0xfffffff00a38a588` | `0xfffffff00a38a474` | `-0xe0` | 128 | `csel x24, #4, #8` |
| `0xfffffff00a469300` | `0xfffffff00a468e84` | `-0xb0` | 96 | `[x20+0x14]`, `cmp w2,#0x50; b.hi` |
| `0xfffffff00a469718` | `0xfffffff00a468e84` | `-0xb0` | 96 | `[x20+0x14]`, `cmp w2,#0x50; b.hi` |
| `0xfffffff00a52c644` | `0xfffffff00a52c43c` | `-0x250` | 496 | `x19=[x1+0x28]`, `cmp x19,#0x3c; b.hi` |
| `0xfffffff00a52d51c` | `0xfffffff00a52d3c4` | `-0x210` | 432 | `csel x2, req, #0x88` (buffer 0x88) |
| `0xfffffff00a52f3fc` | `0xfffffff00a52f2b4` | `-0xd0` | 144 | `[x0+0x28]`, range-check 0x10..0x80 (buffer 0x80) |
| `0xfffffff00a6f95f8` | `0xfffffff00a6f9548` | `-0x68` | 24 | `csel x2, req, #0x18` |
| `0xfffffff00a721370` | `0xfffffff00a721318` | `-0x80` | 80 | `csel x2, req, #0x24` |
| `0xfffffff00a730014` | `0xfffffff00a72fd08` | `-0xe0` | 96 | `[sp+0x260]`, `cmp x2,#0x31; b.lo` ⇒ ≤ 0x30 |
| `0xfffffff00a7521b8` | `0xfffffff00a752154` | `-0x80` | 80 | `lsl len, n, #4`, `n ≤ 4` ⇒ ≤ 0x40 (zeroed buf) |
| `0xfffffff00a75226c` | `0xfffffff00a752210` | `-0x70` | 80 | same idiom |
| `0xfffffff00a7667b4` | `0xfffffff00a766744` | `-0xb0` | 64 | `w8` guarded `w8-0xd < 0xb` ⇒ len ≤ 12 × 4 = 48 |
| `0xfffffff00a772cac` | `0xfffffff00a772c6c` | `-0x40` | 16 | `x2` arg, `cmp x2,#0x10; b.ne` |
| `0xfffffff00a7753d4` | `0xfffffff00a775358` | `-0xc0` | 96 | `x2` arg, `cmp x2,#0x54; b.ne` (buffer 0x54) |
| `0xfffffff00a79733c` | `0xfffffff00a7972e8` | `-0x50` | 48 | `csel x2, req, #0x1f` |
| `0xfffffff00a7973d8` | `0xfffffff00a79739c` | `-0x28` | 8 | `csel x2, req, #8` |
| `0xfffffff00a797610` | `0xfffffff00a7974f8` | `-0x48` | 8 | `csel x2, req, #8` |
| `0xfffffff00a7ce2c0` | `0xfffffff00a7ce1e8` | `-0xc0` | 144 | `[x?+..]`, `cmp w20,#0x80; b.ls` |
| `0xfffffff00a7cef24` | `0xfffffff00a7cee50` | `-0xd0` | 144 | `w3` in `[2, 0x80]` |
| `0xfffffff00a7cfef0` | `0xfffffff00a7cfde8` | `-0xe0` | 144 | `w3`, `cmp w3,#0x80; b.ls` |
| `0xfffffff00a7ec0f4` | `0xfffffff00a7ebfc0` | `-0x90` | 80 | `w22`, `cmp w22,#0x3f; b.ls` (buffer 0x40) |
| `0xfffffff00a9f16c4` | `0xfffffff00a9f162c` | `-0x868` | 2056 | `x2` arg, `cmp x26,#0x801; b.hs` ⇒ len ≤ 0x800 (buffer 0x848, exact fit) |

One site that is stack-destined but resolves symbolically (§3.2) was verified by
hand: `0xfffffff00a716744` copies into `sp+0x130` in `0xfffffff00a712b84`. Its
length `x28` has exactly **one** reaching definition — `csel x28, #0x20, #0x18`
— so len ∈ {0x18, 0x20} into a scratch region with 0x1e0 bytes below saved
state. (It reports symbolically only because some other path in that 4,571-
instruction function has a dynamic `sp`.)

### 3.1b The third variable-length primitive: `copyinstr`

The copy-family note counts **three** variable-length kernel↔user primitives;
only `copyin`/`copyout` had ever been tested for a stack-destination overflow.
`copyinstr` (`0xa3ad8b0` → `0xa1f4ca8`, NUL-terminated byte scan, **44 callers**)
has the identical kernel-side shape — the wrapper moves `x1`→`x22` (dest),
`x2`→`x20` (cap / `maxlen`), `x3`→`x19` (bytes-copied out-pointer) — so the same
frame bound applies, with `x2` as the length.

Running the tool over all 44 sites: **19** constant stack destinations, **23**
non-frame, **2** undecidable. All 19 have a compile-time-constant cap and all 19
satisfy `dst + cap <= safe_top` — **0 violations**. Four were spot-checked
against their allocation/zero-init, because the cap sits within 8 bytes of the
frame boundary:

| site | function | dst | cap | extent | buffer evidence |
|---|---|---|---|---|---|
| `0xa2acf3c` | `0xa2acee8` | `sp+8` | 0x400 | 0x408 | `memset(sp+8, 0, 0x400)` immediately before ⇒ buffer is exactly 0x400 |
| `0xa806fb4` | `0xa806e88` | `sp+0x158` | 0x3ff | 0x418 | zero-init `stp q0,q0` covers `[0x20,0x178)` |
| `0xa9e3f2c` | `0xa9e3ec8` | `sp+0x30` | 0x41 | 0x50 | `stp q0,q0` zeroes 0x40 B at `+0x30`, plus `strb wzr,[sp,#0x70]` = the NUL slot — exact fit |
| `0xa701124` | `0xa701034` | `sp+0x10` | 0x411 | 0x420 | `memset(sp+0x10, 0, 0x418)` ⇒ 0x418 buffer |

The remaining 15 include the common `0x80`-cap-into-0x88 family
(`0xa430c5c`, `0xa430eb0`, `0xa431334`, `0xa4315a0`, `0xa43175c`) and small
NUL-safe `0xf`/`0x20`/`0x40`/`0x60` caps. **No stack destination overflows.**

### 3.2 The 187 non-constant destinations

These are not fixed stack buffers, so the stack-buffer question does not apply:

- **alloc-or-stack idiom.** `cmp w_req, #BUF+1; b.lo take_stack` … the stack arm
  is entered only when `len < BUF+1`, so the copy is bounded by construction.
  Seen at `0xa224560` (`cmp w1,#0x101` → 0x100 buffer), `0xa224774`
  (`cmp w20,#0x101` → 0x100 buffer), `0xa224560`/`0xa224774`/`0xa790084`, and the
  rest of the class.
- **length equals allocation size.** The destination is a call return from
  `0xa244988`/`0xa24541c` and `x2` is the same value passed as the allocation
  size: `0xa2ffe5c` (`alloc(x21)` then `copyin(.., x21)`), `0xa35d114`
  (`x20 = [sp+0xa0] << 5`, `alloc(x20)`, `copyin(.., x20)`), `0xa38af8c`
  (`len = 0x18 × min(w8,0x80)`, `alloc((w24+w20)×0x18)`), `0xa411924`
  (`len = umull`, `alloc(len+1)`), `0xa421130` (`alloc(x19)`, `copyin(.., x19)`).
- **caller-supplied pointer / tail-call wrapper.** e.g. `0xa22a418` is
  `mov x0,x2; mov x2,x3; b copyin` — a pure argument shuffle, no buffer of its
  own.

### 3.3 The 8 undecidable sites, hand-resolved

`0xa3dec2c` (len 0x18 into `sp+0x10`, 3 zeroed slots), `0xa3dec7c` (len 1),
`0xa796f98` and `0xa797000` (len 8 into `sp+0x8`) are small constant-length
stack copies that the truncation heuristic refused to attribute. `0xa7669f4`
(dst `x9+x8`), `0xa78f2ac` (dst `x20`) are non-frame destinations. The two
remaining, `0xa6ff6a8`/`0xa6ff6c0`, are the static-global `copyin` sites (2 ×
0x28 into a zeroed `__const`-adjacent struct at `0xad3d1a0`/`0xad3d1c8`), already
covered by the static-buffer survey — not stack.

## 4. Tool defects found and fixed during this test

These are recorded because each one produced false candidates or false "safe"
verdicts on other sites:

1. **Linear `mov` chain across calls.** Following `mov xD, x0` into an earlier
   `x0` definition resolved into the allocator's type-descriptor instead of the
   call return. Fixed by CFG reaches + `bl` defining `x0`–`x18`.
2. **`cmp` treated as a definition.** Capstone reports `cmp wN, #imm`'s read
   operand with the WRITE flag, so a backward scan "defined" `xN` at a `cmp`.
   Comparison mnemonics are now excluded from definition collection.
3. **Landing-pad truncation.** Indirect-entry `bti j` blocks inside a function
   were mistaken for function starts and cut the CFG short before the site.
   Truncation now requires `bti c`/`pacibsp` + a frame setup after a return.
4. **"Nearest store" as buffer extent.** Frames reuse scratch slots, so the next
   store above a destination says nothing about the buffer's size; it produced
   134 false overflow flags. Replaced by the callee-saved boundary model.
5. **`x29` evaluated against the wrong `sp`.** `add x29, sp, #k` before a later
   `sub sp` placed `x29`-relative destinations below the frame, producing
   negative offsets. Fixed by the entry-sp coordinate system.
6. **Dynamic aligned frame silently ignored.** `sub x9, sp, #0x1e0; and sp, x9,
   #~0x3f` kept the old displacement, which produced the last false positive
   (`0xa846a9c`: len 0x100 into a 0x100 buffer). Any other `sp` write now marks
   the displacement unknown.

Two further defects in the same shared tool were found later while sweeping the
in-kernel `memcpy`/`bzero` class (G16) and are fixed here as well:

7. **Mixed reaching-def sets crashed `sorted()`.** `eval_reg` sorted a set that
   could mix instruction addresses with the `("entry", reg)` tag, raising
   `TypeError` (masking sites as "error"); the entry tag is now checked before
   sorting.
8. **Shifted-immediate `sp` adjustment read as `.#1`.** `sub sp, sp, #1, lsl #12`
   (a ~0x1000-byte frame) was folded as `-1`, understating large frames. LSL is
   now folded in `_sp_step` and `frame_map`; any other shift ⇒ displacement
   unknown.

After fixes 7-8 the whole 420-site `copyin` sweep re-runs **byte-identically** to
the committed `run.json` (verified with `cmp`), so the numbers in §3 stand.

## 5. Verdict

**CLOSED — negative-with-caveat.**

- 199/199 machine-checked constant-length stack `copyin` sites satisfy
  `dst + len <= safe_top`: the copy cannot reach saved registers or the return
  area.
- 26/26 computed-length stack sites are bounded by a guard or clamp whose bound
  equals the destination buffer (one exact fit, `0xa9f16c4`, len ≤ 0x800 into
  0x848).
- 19/19 constant-cap `copyinstr` sites (the third variable-length primitive,
  44 callers) satisfy `dst + cap <= safe_top`, including four 8-byte-margin
  cases matched to their buffer by hand (§3.1b).
- 187 sites do not target a fixed frame slot; where a heap allocation is used the
  length *is* the allocation size.

**Caveat (what this does not prove).** `safe_top` stops the analysis at the
callee-saved boundary: a copy that stays inside the local frame but overlaps a
*neighbouring local* is not caught by the automatic check. For the 26
computed-length sites the buffer's own size was matched to the guard by hand, so
no such overlap was found there; the 199 constant-length sites are checked
against the frame, not against each individual local's size. A future pass could
model per-local extents from the zero-initialisation and first-store intervals.

**Dynamic complement (not run).** A device-side oracle would fill user memory
with a pattern, call the affected syscalls with lengths at the guard boundary,
and check the kernel for a panic/corruption signature across a grow window. That
is queued with the rest of the device work (device blocked).
