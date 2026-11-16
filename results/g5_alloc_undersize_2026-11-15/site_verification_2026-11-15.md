# G5 site attribution fix + disassembly verification of all 23 `converge` sites (2026-11-15)

Host-only. Corrects the G5 numbers committed at `f66490fe`. No device claim.
Companion to `README.md`, `run.txt`, `run.json` in this directory.

## 1. What was wrong

The tracker (`lab/kc/alloc_undersize.py`, `taint_function`) returned at the
**first** `copyin` it disassembled, not at the call site it was asked about:

```python
if tgt == copyin_va:            # fires at the first copyin in the function
    ... return ...
```

A kernel function may contain several `copyin` calls — **85 do**, and 245 of the
420 call sites live in them. For every site that was not its function's first
`copyin`, the tool reported the *first* site's state. That is a fabricated
converge (or a fabricated anything), independent of the size-equality rule.

Fix: `taint_function(data, regions, fstart, site, copyin_va)` returns only when
`ins.address == site`. Earlier `copyin` calls are then treated as ordinary
clobbering calls (they pop `x0..x18`), which they are.

## 2. What it changed

| | committed `f66490fe` (buggy) | corrected |
|---|---|---|
| recall (x1 → allocator) | 41/420 | **49/420** |
| converge | 19 | **23** |
| unknown | 20 | 23 |
| no-size | 2 | 3 |
| SUSPECT/OVERFLOW | 0 | **0** |

Two sites show the fix directly:

* `0x…a792b58` — **was** `converge`, **now removed**. The function
  (`0x…a792a2c`) has two `copyin` calls. The tracked allocation is filled by the
  *first* (`0x…a792b44`: alloc size `x19` == copy len `x19`). The second call is
  `copyin(x0=x20, x1=sp+8, x2=0x10)` — a 16-byte **stack** buffer, nothing to do
  with the allocation. Attributing the first site's identity to it was wrong.
* `0x…a77312c` — **was** `converge`, **now `no-size`** (under-decides). By
  disassembly it *is* a converge (`mov x20,x2; mov x1,x2` … `mov x2,x20`), but
  the linear scan cannot reconstruct that `x2` at the branch target; the tool now
  reports `no-size`, which is the safe direction.

## 3. Independent verification of all 23 converge sites

Every site below was read from disassembly: the allocator's size argument and the
`copyin` length are set from the **same register** (alloc size == copy len), so
the copy cannot exceed the allocation. (`†` = also carries a bounds guard.)

| `copyin` site | alloc size | copy len | register |
|---|---|---|---|
| `0x…a2ffe5c` | `csel w24,…; mov w21,w24; mov x1,x21` | `mov x2,x21` | `x21` |
| `0x…a35cab4` | `mov x1,x24` | `mov x2,x24` | `x24` |
| `0x…a35d114` | `lsl x20,x8,#5; mov x1,x20` | `mov x2,x20` | `x20` |
| `0x…a421130` | `mov x1,x19` | `mov x2,x19` | `x19` |
| `0x…a4495a0` | `lsl w20,w22,#2; mov x1,x20` | `mov x2,x20` | `x20` |
| `0x…a4606d4` | `lsl w24,w22,#3; mov x1,x24` | `mov x2,x24` | `x24` |
| `0x…a4b794c` | `ubfiz x20,x25,#5,#32; mov x1,x20` | `mov x2,x20` | `x20` |
| `0x…a503b58` | `mov x1,x20` | `mov x2,x20` | `x20` |
| `0x…a5040cc` | `mov x1,x20` | `mov x2,x20` | `x20` |
| `0x…a52c6c0` | `mov x1,x19` | `mov x2,x19` | `x19` |
| `0x…a52e274` | `mov x1,x20` | `mov x2,x20` | `x20` |
| `0x…a530788` | `mov x1,x20` | `mov x2,x20` † | `x20` |
| `0x…a530b70` | `mov x1,x20` | `mov x2,x20` † | `x20` |
| `0x…a5c9c0c` | `lsl w23,w27,#7; mov x1,x23` | `mov x2,x23` | `x23` |
| `0x…a714ccc` | `lsl x22,x19,#4; mov x1,x22` | `mov x2,x22` | `x22` |
| `0x…a764308` | `mov x1,x21` | `mov x2,x21` | `x21` |
| `0x…a7730bc` | `mov x20,x2; mov x1,x2` | `mov x2,x20` | `x2` |
| `0x…a778c1c` | `mov x1,x19` | `mov x2,x19` † | `x19` |
| `0x…a787d6c` | `csel w21,…; mov x1,x21` | `mov x2,x21` | `x21` |
| `0x…a791c58` | `mov x1,x27` | `mov x2,x27` | `x27` |
| `0x…a792808` | `csel w21,…; mov x1,x21` | `mov x2,x21` | `x21` |
| `0x…a792b44` | `mov x1,x19` | `mov x2,x19` | `x19` |
| `0x…a7ce44c` | `mov x1,x3; mov x24,x3` | `mov x2,x24` | `x3` † |

Two guards are notable:

* `0x…a530788` / `0x…a530b70`: `cmp x20,x8; b.hi …` — skip the copy if the length
  exceeds the remaining room.
* `0x…a778c1c` / `0x…a7ce44c`: `subs x8,x21,x19; ccmp x2,x8,#2,hs; b.ls …;
  brk #0x5519` — a hard trap if `x2 > buffer_remaining`.

**23/23 verified. 0 SUSPECT / 0 OVERFLOW.** The G5 verdict is unchanged
(`CLOSED — negative-with-caveat`); only the decidable sample grew and one
fabricated converge was removed.

## 4. Reproduce

```bash
python3 lab/kc/alloc_undersize.py --json results/g5_alloc_undersize_2026-11-15/run.json \
  > results/g5_alloc_undersize_2026-11-15/run.txt
```

No uid-0, no kernel read/write primitive; standing gate unchanged (`target proof:
CLOSED`, kread `NONE`, kwrite `NONE`, uid 501).
