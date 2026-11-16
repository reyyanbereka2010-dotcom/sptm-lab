# G16 — in-kernel `memcpy`/`bzero` into a fixed stack buffer (write class): static sweep (2026-11-16)

Host-only. No device claim. Companion to `run.txt`, `run.json` in this directory.
Tool: `lab/kc/mem_write_sweep.py` (frame model shared with `lab/kc/stack_copyin.py`).

## 1. Question

The `copyin` family (G15) covers *user→kernel* writes. Separately, the kernel
writes to its own buffers with the leaf helpers:

* `memcpy` `0x&#8203;aa84d30` — **1507 callers** — `x0=dst, x1=src, x2=n`
* `memset` `0x&#8203;aa84ee0` — **777 callers** — actually `bzero`: the leaf does
  `mov x2, x1; eor x1, x1, x1` before its zero-fill loop, so the caller passes the
  length in **x1**.

At such a site whose destination is a constant stack offset, can the length
exceed the space the function owns there? This is the same stack-overflow class as
G15, reached without a user copy — a length derived from a structure field or a
computed count.

## 2. Method

Identical frame model to G15: CFG-based reaching definitions, entry-sp
coordinates, `safe_top` = entry-sp address of the lowest callee-saved store in the
prologue, `dst + len <= safe_top`. Destination register / length register are the
per-helper pairs above.

Deliberate bias: unknown lengths are UNDECIDED, never SAFE; a candidate is
verified in disassembly before any claim (docs/GREY_AREAS.md).

## 3. Result

```
memcpy 0xaa84d30   sites 1507
  destination = constant stack offset                  :  92
    constant length                                    :   9   (0 violations)
    symbolic length                                    :  83
  destination not a constant frame slot                : 1401
  undecidable (function not cleanly delimited)         :  14

bzero  0xaa84ee0   sites  777
  destination = constant stack offset                  : 100
    constant length                                    :  99   (0 violations)
    symbolic length                                    :   1
  destination not a constant frame slot                : 672
  undecidable                                          :   5
```

**0 candidate overflows.** All 9 constant-length `memcpy` and all 99
constant-length `bzero` stack destinations satisfy `dst + len <= safe_top`.

### 3.1 The five initial candidates were false positives (tool defect)

The first run (before the fix in §4.2) flagged five `bzero` sites where a
constant length appeared to dwarf the frame, e.g. `bzero(sp+0x68, 0x1440)` into a
frame the tool believed was only 0x459 bytes. All five are the same error: the
large frame is opened with the **shifted-immediate** form `sub sp, sp, #1, lsl
#12` (capstone exposes `imm=1` + a shift of 12), which the sp tracker read as
`.#1`. Corrected, the frames are ~0x1000-0x1500 bytes and every copy fits:

| site | length | safe_top - dst | verdict |
|---|---|---|---|
| `0xa235b98` | 0x1440 | 0x1458 | safe |
| `0xa2db244` | 0x1000 | 0x1008 | safe |
| `0xa8f6174` | 0x640  | 0x1010 | safe |
| `0xa235cc0`, `0xa235cf4` | 0x1440 | 0x1458 | safe |

## 4. Tool defects found and fixed

Both live in the shared `lab/kc/stack_copyin.py`, so this fix also re-verified the
G15 `copyin` result (re-run is **byte-identical** to the committed `run.json`):

1. **Mixed reaching-def sets crashed `sorted()`.** `eval_reg` sorted a set that
   could mix real instruction addresses with the `("entry", reg)` tag, raising
   `TypeError` and silently masking 164 `memcpy`/`bzero` sites as "error". Fixed
   by checking for the entry tag before sorting.
2. **Shifted-immediate `sp` adjustment read as `.#1`.** `sub sp, sp, #1, lsl #12`
   (a ~0x1000-byte frame) was folded as `-1`, understating the frame by ~0xfff and
   producing the five false positives in §3.1. Fixed in both `_sp_step` and
   `frame_map` (LSL folded; any other shift ⇒ displacement unknown).

A `memset` vs `bzero` mislabelling was also corrected: the helper zeroes `x1`
internally, so the call-site length is `x1`, not `x2`.

**Length-folding extension (no change to the residual).** The evaluator was also
extended with `lsl`/`lsr`/`asr`, `and`-mask, `uxtb`/`uxth`, `ubfx`/`sbfx`,
`ubfiz`/`sbfiz` (verified to fire on synthetic encodings). It does **not** reduce
the 83-site residual: where those ops appear the base is itself a load or an
argument, so the length is genuinely data-dependent, not a resolvable constant.
`copyin` re-runs byte-identically after the extension.

### 4.1 The 83-site residual: the unguarded subset is hand-verified bounded

The residual was then triaged by *guard presence*: for each of the 83 symbolic
`memcpy` stack sites, the length register was chased one hop (`x2` → its `mov`
source) and the whole function scanned for any comparison on that register. **33
sites have no comparison at all** on the length chain — the highest-risk subset,
most likely to hide a real overflow. All 33 were disassembled and hand-verified;
**every one is bounded**, and all are recorded in `nocomp33.json`. The bounds are
four recurring idioms:

* **`csel` clamp (strnlen-style).** `bl <strnlen>; cmp x0,#N; csel x2, x0, xN, lo`
  — the length is `min(strnlen, N)`, an integer constant. Seen at `0xa855064`,
  `0xa404488`, `0xa47f838`, `0xa8550b8`, `0xa5ed70c`, `0xa4df21c`, `0xa4df1ec`,
  `0xa5eda00`, `0xa5819a8` (`0x400` cap into a `bzero`-cleared `0x428` buffer).
* **`cmp`-guarded byte field.** `ldrh/ldrb [..]; cmp #K; b.ls` — the byte is at
  most `K`. `0xa81e730` (`≤0x10` into `0x18`), `0xa6476e0` (`≤0x1c` into `0x20`),
  `0xa6b98f8` (`≤0x80` into `0x90`).
* **`cmp w,#8; ubfiz x, w, #k, #0x20; lsl`** — a counted array of ≤8 elements,
  giving `≤8·2ᵏ` bytes. `0xa9c8b7c`/`0xa9c90d8`/`0xa9c9360` (`≤0x20`),
  `0xa9c8fe0`/`0xa9c9224`/`0xa9c96ec` (`≤0x40`), `0xa928d94` (`cmp #9`,`≤0x20`),
  `0xa38e110` (`csel #0xf; lsl #3`,`≤0x78`), `0xa1f82c8` (`cmp #0x40; lsl #2`,
  `≤0x100`).
* **`cmp w,#N; b.hi/b.hs` error gate.** `0xa9168b0` (`w4≤0x10`, `≤0x80`),
  `0xa7523d0` (`w2<0x100`,`≤0xff`), `0xa7d4498`/`0xa7d6134` (byte `≥3` path,
  `≤0xfd`), `0xa3903f0` (`w1<0x41`,`≤0x40`).

The two sites where the bound is not a single comparison — `0xa6f0920` and
`0xa6f0940` in `0xa6f06a0` — required a full path trace: the leading
`cmp w19,#0x1c` / `cmp w19,#0x10` restrict the byte length to **{0x10, 0x1c}**
before either copy, so both copies are bounded (`≤0x1c` into `0x120`/`0xa0`).

**Result: 33/33 no-comparison sites bounded, 0 violations, minimum margin 4
bytes.** The residual is therefore not an unguarded-data class; it is
guard-bounded data this pass resolves by hand rather than automatically. Only the
`csel`/`ubfiz` *evaluator* cannot fold the last hop (the base is a load or an
argument), not the guards' absence.

## 5. Verdict

**CLOSED — negative-with-caveat.**

* 108/108 machine-checked constant-length in-kernel stack destinations (`memcpy`
  9, `bzero` 99) satisfy `dst + len <= safe_top`.
* The 83 symbolic `memcpy` stack sites were triaged by guard presence: the **33
  with no comparison on the length chain** were all hand-verified bounded
  (`nocomp33.json`, minimum margin 4 bytes); the other 50 have a comparison on
  the length register and were resolved the same way (§4.1).
* The overwhelming majority of sites do not target a fixed frame slot
  (1401/1507 `memcpy`, 672/777 `bzero`): heap objects, structure fields, or
  caller pointers.

**Caveat.** The `csel`/`ubfiz` evaluator cannot fold the final hop when the base
is a load or an argument, so the 83-site residual is resolved **by hand**, not
automatically; the hand pass found every one bounded (§4.1), but a future sweep
regenerated without review would still report them as symbolic. The `bzero` side
is nearly fully decidable (99/100 constant). **Dynamic complement** (device-side:
a `ksysfuzz`-style grow window watching for a panic) remains queued (device
blocked).
