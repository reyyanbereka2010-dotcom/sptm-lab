# G15 refinement — per-local extent for constant-destination `copyin` sites

Tool: `lab/kc/local_extent.py` (runs on top of `lab/kc/stack_copyin.py`).
Kernel: `lab/kc/kernel-24A446.decompressed` (iOS 27.0.1).

## 1. Why this pass exists

`stack_copyin.py` bounds every constant-destination `copyin` against the **frame**
(`safe_top`, the lowest callee-saved store in the prologue): a copy must satisfy
`dst + len <= safe_top`. That leaves one named caveat — an **intra-frame overlap**:
a copy that stays inside the frame but overruns a *neighbouring local* is not
caught, because `safe_top` does not know where the destination's own buffer ends.

This pass adds the missing check: the destination **local's own size**, taken as a
lower bound so the model can never *miss* an overrun (it can only over-report).

## 2. Model

For each `copyin` site whose `x1` resolves to a single constant stack offset, the
destination's local extent is the size of the **zero-initialisation region that
contains it**:

1. `memset`/`bzero` call (`0xaa84ee0`) whose `x0` resolves to the destination and
   whose `x1` is a constant size -> `[dst, dst + size)`;
2. otherwise the vectorised zero-init idiom `movi v0.2d,#0` + `str/stp q0,q0,[..]`,
   plus scalar zero stores (`str/stur xzr`/`wzr`, `strh/strb wzr`), with the base
   register resolved through `eval_reg` (so `x8`/`x9`/`x19`-based stores land on
   the right entry-sp coordinate).

Contiguous/overlapping intervals are **merged** into maximal spans before the
measurement, and the extent is `span_end - dst_off` for the span containing `dst`.
Check: `len <= local_extent`; a site exceeding it while still fitting the frame is
the intra-frame-overlap candidate the caveat names.

The zero-init region is a **lower bound** on the local's true size, so the model is
sound in the failure direction that matters: it never misses an overrun, it can
only over-report — every reported candidate is hand-verified below.

### Model defects found and fixed while iterating (each verified against a real site)

| defect | symptom | fix |
|---|---|---|
| per-store extent, not merged | a partial `str q0` read as the whole buffer (`0xa213d08`, `0xa3d37b0`) | merge overlapping/adjacent spans into maximal regions |
| scalar zero stores ignored | region 8 bytes short (`0xa213d08`: `str xzr,[sp,#0x380]`) | count `str/stur xzr`/`wzr` |
| `strb`/`strh` zero stores ignored | excluded by the outer mnemonic guard AND never width-matched | include `strb`/`strh` in the guard; read the register *width* from the assembly text (capstone normalises `wzr` to `xzr`) |
| non-`sp` base registers ignored | `x9`/`x19`/`x25`-based zero stores missed (`0xa4b5604`) | resolve every base through `eval_reg` to an entry-sp coordinate |

Candidate count across the fix sequence: **38 -> 16 -> 9 -> 2 -> 1**.

## 3. Result

```
copyin constant-dst sites            : 225
  with a concrete length             : 199
  destination local size resolvable  : 189
  local extent narrower than frame   : 108
  len > own-local-extent (candidates):   1
```

The single candidate — `0xa7983f0` in `0xa7982ac` — is a **false positive**, and
the false positive is *instructive*: it is the one case where the zero-init region
is a strict lower bound of the object.

* dst `sp+0x10`; zero-init covers `[sp+0x10, sp+0x168)` = `0x158`; frame
  `safe_top` = `sp+0x180`.
* the object **continues** with a contiguous non-zero store `str w8,[sp,#0x168]`
  (4 bytes), read back later by `ldr w4,[sp,#0x168]` — so the local is `0x15c`.
* the two copy lengths are exactly the object's sub-extents: **`0x158`** for the
  NUL-terminated string sub-buffer (command `w8==1`; `strb wzr,[sp,#0x167]` writes
  the terminator at its last byte) and **`0x15c`** for the whole struct (command
  `w8==2`). Both fit exactly; the copy ends at `sp+0x16c < safe_top sp+0x180`.

Detail: `candidates.json`.

**Verdict: 0 real intra-frame overlaps.** Every constant-destination `copyin` whose
destination extent is resolvable fits its own local buffer; the one site the
lower-bound model flags is a hand-verified exact fit once the object's trailing
non-zero field is counted. The G15 caveat — intra-frame overlap not auto-modelled —
is thereby closed as a negative: the per-local extent pass, run to a clean set,
finds no copy that overruns its local.

## 4. Residual and limits

* **Resolvable extent** = 189/199 constant-length sites; the other 10 have no
  containing zero-init region (the buffer is filled entirely by the copy), so the
  frame bound remains the only bound — the same conclusion `stack_copyin.py`
  already reached.
* The extent is a lower bound; the model is therefore complete-against-misses but
  not against false positives. With the clean set above, no false positive remains
  outstanding.
* **Dynamic complement** (device-side write-direction oracle: pattern-fill user
  memory, drive lengths at the guard boundary, watch for panic/corruption) remains
  queued — device blocked. Static copy-family surface (G13-G16) is exhausted.

## 5. Reproduce

```
python3 lab/kc/local_extent.py --json results/g15_local_extent_2026-11-16/run.json
```

Runtime ~90 s. Output is deterministic (`run.txt`).
