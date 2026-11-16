# G14 — uninitialised-stack `copyout` leak: static coverage test (2026-11-15)

Host-only. No device claim. Companion to `run.txt`, `run.json` in this directory.
Tool: `lab/kc/stack_leak.py`. This is the decisive test G14 named.

## 1. Question

At a `copyout(stack_buf, user, len)` site, are all `len` bytes of the kernel
**stack** source written before the copy? A byte never written (on any path) and
not covered by a call taking a stack pointer is a stack info-leak — a real
kernel-memory-disclosure primitive. This is a *write-coverage* question, distinct
from G13 (allocation size) and G5 (allocation size, write direction).

## 2. Method (sound-by-over-approximation)

`lab/kc/stack_leak.py`:

1. Restrict to `copyout` (`0x…a3ada3c`) sites whose kernel source `x0` is a
   constant stack address (`mov x0, sp` → off 0, `add x0, sp, #k` → off k) and
   whose length `x2` **constant-propagates** to an integer `L`. Symbolic lengths
   are left undecided (the honest limit).
2. Collect the **whole-function union** of bytes written by direct stores whose
   destination resolves to a constant `sp+offset` — `str`/`stp`/`stur`/…,
   including FP/vector regs (`q` = 16 B, so `stp q0,q0` writes 32 B) and stores
   through a register known to hold `sp+const`. The union is path-independent: a
   byte absent from it is unwritten on **every** path, so no CFG is needed for
   the "definitely unwritten" half.
3. **Conservative call-coverage:** any call that receives a register holding a
   constant `sp+const` pointer marks `[c, +∞)` as "possibly written", so a helper
   that fills the buffer suppresses the site. Bias: never invent a leak.
4. A site is a **candidate** only if some byte of `[off, off+L)` is neither in
   the written union nor call-covered. Every candidate is re-checked in
   disassembly before any statement is made.

## 3. Result

```
copyout sites                                    : 550
  stack source (mov x0,sp / add x0,sp,#k)        : 292
    constant length, sp stable (decidable)       : 251
      fully written by direct stores             : 159
      clean only via call-coverage               :  17
    length not constant (undecided statically)   :  41
    skipped (sp modified before the site)        :  75
  CANDIDATE leaks (unwritten bytes)              :   0
```

**0 leaks.** 176 of the 251 decidable sites are fully accounted for — 159
provably written byte-for-byte by direct stores in the same function, 17 filled
by a helper the function calls with a stack pointer. **0 sites** leave any byte
of the copied range unwritten.

### 3.1 A real false positive, caught and fixed

The first run reported exactly one candidate, `0x…a725df0` (`src=sp+0x10`,
`len=0x90`). Disassembly showed the frame is **zero-initialised with vector
stores**:

```
0x…a725af0: movi v0.2d, #0
0x…a725af4: stp q0, q0, [sp, #0xc0]     ; writes 32 B, not 16
0x…a725af8: stp q0, q0, [sp, #0xa0]
0x…a725afc: stp q0, q0, [sp, #0x80]
0x…a725b00: stp q0, q0, [sp, #0x60]
0x…a725b04: stp q0, q0, [sp, #0x40]
0x…a725b08: stp q0, q0, [sp, #0x20]
0x…a725b0c: str q0, [sp, #0x10]
```

The tool had modelled an `stp` of two vector registers as 8 B + 8 B (a `x`-pair)
instead of 16 B + 16 B, so half of each zero-store was "missing". Fixing the pair
width to the actual register width shows the frame fully zeroed (`written` covers
`[0x0,0x110)`, the buffer is `[0x10,0xa0)`), and the candidate disappears. This
is the positive control: the checker **does** flag under-counted coverage.

### 3.2 Spot checks

| site | src | len | written intervals (frame) | covered |
|---|---|---|---|---|
| `0x…a22296c` | `sp+0x8` | `0x8` | `[0x8,0x10)` | yes (exact) |
| `0x…a2cecf4` | `sp+0x10` | `0x28` | `[0x8,0x60)` | yes |
| `0x…a725df0` | `sp+0x10` | `0x90` | `[0x0,0x110)` | yes |
| `0x…a223a94` | `sp+0x4` | `0x4` | `[0x4,0x20)` | yes |

## 4. Honest limit

* **41** stack-source sites have a **non-constant** length at the call (computed
  from a loop bound / request size), so a static coverage check is not available;
  a symbolic-range or dynamic test is required.
* **75** sites are skipped because `sp` is modified before the site (a second
  frame adjustment / conditional epilogue); the linear scan cannot fix an offset
  space there.
* **17** "clean" sites rest on call-coverage — i.e. a helper received a stack
  pointer and *probably* filled it. That is the conservative direction (it can
  hide a leak a helper does not fill), not a proof.
* Non-constant-length and non-stack sources are out of scope here; the
  allocation-size halves are G5 (write) and G13 (read).

Within those limits: **no uninitialised-stack `copyout` leak in the decidable
set.** The class stays *sampled-negative*, not proven.

No uid-0, no kernel read/write primitive; standing gate unchanged (`target proof:
CLOSED`, kread `NONE`, kwrite `NONE`, uid 501).
