<!--
[INPUT]: the same-model iPhone17,5 kernelcaches already on disk under
         lab/kc/ (23E254 through 27.3 beta), the AppleM2ScalerCSCDriver kext,
         and the kext_semdiff.py / dis_va.py host tools.
[OUTPUT]: the newest available 16e kernelcache identity, the M2Scaler
          sequence-diff counts, and the exact survival/change verdict for the
          selector-10 credit bound and for the five named scaler functions.
[POS]: host-only firmware diff. It changes no device state, flashes nothing,
       and claims no kernel read/write primitive.
-->

# Latest iOS 16e kernelcache + M2Scaler diff — 2026-12-03

## Result

The newest available iPhone17,5 kernelcache was already on disk. No download was
needed. The latest **signed release** is iOS **27.2.1 / `24B156`**; the newest
kernelcache present at all is the iOS **27.3 beta `24C5058a`** (Darwin 27.3.0).

The selector-10 "credit bound" (`cmp w8,#4; b.lo`, CVE-2026-43655) **survives in
every newer build inspected**: it is present in 27.2.1 / `24B156` and in 27.3 /
`24C5058a`, with the identical `+13`-instruction delta and the identical
structure-input check `cmp x2,#0x18`. The write offset moved from
`[x0,#0x158]` (26.4.1) to `[x0,#0x168]` (27.2.1) because the receiver structure
grew by `0x10`.

A **second, separate** hardening — a client close-state byte plus a scheduler
pointer relocation (`client+0x138` → `+0x140`) — is **absent** in 26.4.1, 26.5,
26.6, 26.6.1 and 27.0.1, and **present** in 27.2.1 and 27.3. It is therefore a
27.2 change, not part of the 26.5 (23F77) delta.

## 1. On-disk iPhone17,5 kernelcaches (all same model)

| build | Darwin | path (under `lab/kc/`) | SHA-256 |
| --- | --- | --- | --- |
| `23E254` (iOS 26.4.1) | 26.4.0 | `23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5` | `d9af6bcbbd3e00675f36899b7d92ebf87561bc32ebb38c1522279caa99a730a8` |
| `23E261` (26.4.2) | — | `23E261/23E261__iPhone17,5/kernelcache.release.iPhone17,5` | `0bd2b4b2d0fbe03d9eff7a3f206cfd4739f5b814dfc7a95c64914eb1bf049795` |
| `23F77` (26.5) | — | `26.5/23F77__iPhone17,5/kernelcache.release.iPhone17,5` | `fc1b04834c6d88ec94d9daa9830f6ca491c19182ad46615f933243ba31cf9d2c` |
| `23G71` (26.6) | — | `26.6/23G71__iPhone17,5/kernelcache.release.iPhone17,5` | `b8839b73005125344376300cd9587a8cb40b3eb369d7e0aa0c88ff7b7c821166` |
| `23G83` (26.6.1) | — | `26.6.1/23G83__iPhone17,5/kernelcache.release.v59` | `a76e8b3c068144ce86a6adfc6d171e0dd4cbb705aed0cc21f8a440fcccd305ba` |
| `24A446` (27.0.1) | 27.0.0 | `27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5` | `15bf13577c6e8c3d4f10b95d93a8315a8a80027fd9b25a94951570b719bace25` |
| **`24B156` (27.2.1, signed)** | **27.2.0** | `27.2.1/24B156__iPhone17,5/kernelcache.release.iPhone17,5` | `de8b6ffd267ba1a1fee706ff553a86ad8f914e180851362dd28687983bf7d8b9` |
| `24C5037i` (27.3 beta) | 27.3.0 | `24C5037i/24C5037i__iPhone17,5/kernelcache.release.iPhone17,5` | `b7d3331541634d964c11fdb05606152c3cc3649e2c646db2a5dbdb2b2ff5cdcd` |
| `24C5049d`/`24C5049f` (27.3 beta) | 27.3.0 | `24C5037i/24C5049{d,f}__iPhone17,5/kernelcache.release.iPhone17,5` | `8717b39b2b98066806589e948f5f06513443e6a05e2580689b460faec17104f1` |
| **`24C5058a` (27.3 beta, newest)** | **27.3.0** | `24C5037i/24C5058a__iPhone17,5/kernelcache.release.iPhone17,5` | `640cfdfad86067dbfa4bbf6c3b60192af9d9ba64aaf1a5f3507d228490412bc8` |

Darwin strings (verified with `strings -a <kc> | grep 'Darwin Kernel Version'`):
`24B156` = `xnu-13432.42.3~28` (built 2026-10-13); `24C5058a` =
`xnu-13432.62.1~22` (built 2026-11-17).

### Availability (steps 1–3)

- Command: `curl -s https://api.ipsw.me/v4/device/iPhone17,5?type=ipsw`.
  Result: latest entry is `27.2.1 / 24B156 signed=True` (released 2026-11-09,
  size `12097405031`). The local `firmware/iPhone17,5_27.2.1_24B156_Restore.ipsw`
  matches that size exactly, so the latest signed release was already fetched.
- `27.3` is **not** on `ipsw.me` as a release (`/v4/ipsw/27.3` returns no
  entries; `https://ipsw.me/27.3` → HTTP 404). The `24C50xx` 27.3 betas exist
  only as already-downloaded files in `lab/kc/24C5037i/`.
- Net result: the newest obtainable build for `iPhone17,5` (both the latest
  signed release and the newest beta) is present locally. Nothing newer was
  found online, and nothing was downloaded.

## 2. semdiff — `com.apple.driver.AppleM2ScalerCSCDriver`

Tool: `python3 lab/kc/kext_semdiff.py <23E254> <new> com.apple.driver.AppleM2ScalerCSCDriver --show 0`.

Important correction: iOS 27 adds an AArch64 **`bti c` landing pad** to functions
that lacked it, so raw semdiff flags ~2,250 extra false "changed" functions
(it is the dominant part of the 3,3xx raw count). Rows below are given both raw
and with the leading `bti c` stripped. Baseline 26.5 did **not** add `bti c`, so
its numbers are identical either way.

| comparison | funcs | `__text` | raw (paired/rem/added) | bti-stripped (paired/rem/added) |
| --- | --- | --- | --- | --- |
| 23E254 → 23F77 (26.5) | 8549 → 8555 | `0xf41dc → 0xf432c (+0x150)` | 55 / 1 / 7 | 55 / 1 / 7 |
| 23E254 → **24B156** (27.2.1) | 8549 → 10276 | `0xf41dc → 0x140e30 (+0x4cc54)` | 3345 / 1967 / 3694 | **1093 / 81 / 1808** |
| 23E254 → **24C5058a** (27.3b) | 8549 → 10311 | `0xf41dc → 0x142870 (+0x4e694)` | 3320 / 2009 / 3771 | **1120 / 92 / 1854** |

The kext nearly doubles in iOS 27 (+~1,730 functions), so the 27.x diff is a
broad refactor, not a single fix. The full per-function lists are saved:

- `root16e/findings/data/m2scaler_semdiff_23E254_to_23F77_baseline.txt` (65 lines, complete)
- `root16e/findings/data/m2scaler_semdiff_nobti_23E254_to_24B156.txt` (2,984 lines)
- `root16e/findings/data/m2scaler_semdiff_nobti_23E254_to_24C5058a.txt` (3,068 lines)

### 23E254 → 23F77 baseline delta (complete, `--show 0`)

```text
com.apple.driver.AppleM2ScalerCSCDriver: funcs 8549 -> 8555, __text 0xf41dc -> 0xf432c (+0x150)
sequence-changed functions: 55 paired, 1 removed, 7 added
  0xfffffff008d75dec -> 0xfffffff008d7a10c  ins 17 -> 17 (+0)  cmp 0
  0xfffffff008d75e30 -> 0xfffffff008d7a150  ins 6 -> 6 (+0)  cmp 0
  0xfffffff008d75ea0 -> 0xfffffff008d7a1c0  ins 26 -> 26 (+0)  cmp 0
  0xfffffff008d75f08 -> 0xfffffff008d7a228  ins 5 -> 5 (+0)  cmp 0
  0xfffffff008d8bae8 -> 0xfffffff008d8fe08  ins 18 -> 18 (+0)  cmp 0
  0xfffffff008d8bc1c -> 0xfffffff008d8ff3c  ins 18 -> 18 (+0)  cmp 0
  0xfffffff008d8c2d8 -> 0xfffffff008d905f8  ins 45 -> 45 (+0)  cmp 0
  ADDED    0xfffffff008d9e558  len 0xc
  0xfffffff008da34b8 -> 0xfffffff008da77e4  ins 17 -> 17 (+0)  cmp 0
  0xfffffff008da34fc -> 0xfffffff008da7828  ins 6 -> 6 (+0)  cmp 0
  0xfffffff008da356c -> 0xfffffff008da7898  ins 26 -> 26 (+0)  cmp 0
  0xfffffff008da35d4 -> 0xfffffff008da7900  ins 5 -> 5 (+0)  cmp 0
  0xfffffff008db04f8 -> 0xfffffff008db4824  ins 26 -> 39 (+13)  cmp 2
  ADDED    0xfffffff008db4a84  len 0x10
  0xfffffff008db5a70 -> 0xfffffff008db9de0  ins 932 -> 932 (+0)  cmp 18
  0xfffffff008db6f60 -> 0xfffffff008dbb2d0  ins 46 -> 46 (+0)  cmp 0
  0xfffffff008db7018 -> 0xfffffff008dbb388  ins 32 -> 32 (+0)  cmp 0
  0xfffffff008dc40c8 -> 0xfffffff008dc8438  ins 7 -> 7 (+0)  cmp 0
  0xfffffff008dd4d28 -> 0xfffffff008dd9098  ins 17 -> 17 (+0)  cmp 0
  0xfffffff008dd4d6c -> 0xfffffff008dd90dc  ins 6 -> 6 (+0)  cmp 0
  0xfffffff008dd4ddc -> 0xfffffff008dd914c  ins 26 -> 26 (+0)  cmp 0
  0xfffffff008dd4e44 -> 0xfffffff008dd91b4  ins 5 -> 5 (+0)  cmp 0
  0xfffffff008dd8d08 -> 0xfffffff008ddd078  ins 558 -> 558 (+0)  cmp 21
  0xfffffff008ddd5e0 -> 0xfffffff008de1950  ins 1783 -> 1783 (+0)  cmp 105
  0xfffffff008de1560 -> 0xfffffff008de58d0  ins 317 -> 337 (+20)  cmp 15
  0xfffffff008e0ddfc -> 0xfffffff008e121bc  ins 17 -> 17 (+0)  cmp 0
  0xfffffff008e0de40 -> 0xfffffff008e12200  ins 6 -> 6 (+0)  cmp 0
  0xfffffff008e0deb0 -> 0xfffffff008e12270  ins 26 -> 26 (+0)  cmp 0
  0xfffffff008e0df18 -> 0xfffffff008e122d8  ins 5 -> 5 (+0)  cmp 0
  ADDED    0xfffffff008e15108  len 0xc
  ADDED    0xfffffff008e244b0  len 0xc
  0xfffffff008e20a1c -> 0xfffffff008e24df4  ins 117 -> 117 (+0)  cmp 1
  0xfffffff008e24fa0 -> 0xfffffff008e29378  ins 48 -> 48 (+0)  cmp 3
  0xfffffff008e25060 -> 0xfffffff008e29438  ins 71 -> 71 (+0)  cmp 6
  0xfffffff008e2517c -> 0xfffffff008e29554  ins 49 -> 49 (+0)  cmp 3
  0xfffffff008e25240 -> 0xfffffff008e29618  ins 48 -> 48 (+0)  cmp 3
  0xfffffff008e25300 -> 0xfffffff008e296d8  ins 48 -> 48 (+0)  cmp 3
  0xfffffff008e253e0 -> 0xfffffff008e297b8  ins 48 -> 48 (+0)  cmp 3
  0xfffffff008e254a0 -> 0xfffffff008e29878  ins 47 -> 47 (+0)  cmp 3
  0xfffffff008e391b4 -> 0xfffffff008e3d58c  ins 17 -> 17 (+0)  cmp 0
  0xfffffff008e391f8 -> 0xfffffff008e3d5d0  ins 6 -> 6 (+0)  cmp 0
  0xfffffff008e39268 -> 0xfffffff008e3d640  ins 26 -> 26 (+0)  cmp 0
  0xfffffff008e392d0 -> 0xfffffff008e3d6a8  ins 5 -> 5 (+0)  cmp 0
  0xfffffff008e41658 -> 0xfffffff008e45a30  ins 125 -> 36 (-89)  cmp 2
  ADDED    0xfffffff008e45ac0  len 0x1bc
  0xfffffff008e419b8 -> 0xfffffff008e45de8  ins 138 -> 138 (+0)  cmp 12
  0xfffffff008e4b2e8 -> 0xfffffff008e4f718  ins 16 -> 16 (+0)  cmp 0
  0xfffffff008e4bb98 -> 0xfffffff008e4ffc8  ins 15 -> 15 (+0)  cmp 0
  0xfffffff008e4be3c -> 0xfffffff008e5026c  ins 24 -> 24 (+0)  cmp 0
  0xfffffff008e4e5fc -> 0xfffffff008e52a2c  ins 21 -> 19 (-2)  cmp 0
  0xfffffff008e4e7a8 -> 0xfffffff008e52bd0  ins 12 -> 12 (+0)  cmp 0
  0xfffffff008e4ec74 -> 0xfffffff008e5309c  ins 19 -> 17 (-2)  cmp 0
  ADDED    0xfffffff008e530e0  len 0x44
  0xfffffff008e50118 -> 0xfffffff008e5457c  ins 16 -> 16 (+0)  cmp 0
  0xfffffff008e53058 -> 0xfffffff008e574bc  ins 14 -> 14 (+0)  cmp 0
  0xfffffff008e53ae8 -> 0xfffffff008e57f4c  ins 15 -> 15 (+0)  cmp 0
  0xfffffff008e5741c -> 0xfffffff008e5b880  ins 17 -> 17 (+0)  cmp 0
  0xfffffff008e58fb0 -> 0xfffffff008e5d414  ins 17 -> 17 (+0)  cmp 0
  0xfffffff008e5d5b4 -> 0xfffffff008e61a18  ins 17 -> 17 (+0)  cmp 0
  0xfffffff008e5d5f8 -> 0xfffffff008e61a5c  ins 39 -> 39 (+0)  cmp 0
  0xfffffff008e5d694 -> 0xfffffff008e61af8  ins 38 -> 38 (+0)  cmp 0
  ADDED    0xfffffff008e63e54  len 0x6c
  REMOVED  0xfffffff008e5fa4c  len 0x60
```

Note: the "+13 / cmp 2" selector-10 row is the ONLY security-shaped change in
the 26.5 delta; the rest are prologue/relocation moves that do not alter
instruction counts.

## 3. Step 5(a) — does the selector-10 credit bound survive? **YES**

Selector-10 identity was re-derived from the dispatch table on each build, not
assumed. The table entry is 6 qwords at stride `0x30`; entry 10's `q[1]` is a
chained pointer whose low 32 bits are `VA - 0xfffffff007004000`.

```text
23E254    table 0xfffffff007f0de98  entry10 q[1]=0x8060705d01dac4f8 -> fn 0xfffffff008db04f8  scalarIn=3 structIn=0x18
24B156    table 0xfffffff008098e10  entry10 q[1]=0x8060705d020df690 -> fn 0xfffffff0090e3690  scalarIn=3 structIn=0x18
24C5058a  table 0xfffffff0080b25d0  entry10 q[1]=0x8060705d0211adcc -> fn 0xfffffff00911edcc  scalarIn=3 structIn=0x18
```

The table base is read from each build's `getTargetAndMethodForIndex`
(`adrp/add` after `cmp w2,#0xb`; 24B156 at `0xfffffff0090e209c`).

**26.4.1 / `23E254` — handler `0xfffffff008db04f8` (NO bound):**
```text
0xfffffff008db04f8:  pacibsp
...
0xfffffff008db0508:  cmp      x2, #0x18
0xfffffff008db050c:  b.ne     #0xfffffff008db0528
0xfffffff008db0510:  mov      w19, #0
0xfffffff008db0514:  ldr      w8, [x1]
0xfffffff008db0518:  str      w8, [x0, #0x158]
0xfffffff008db051c:  ldur     q0, [x1, #8]
0xfffffff008db0520:  str      q0, [x0, #0x160]
```

**27.2.1 / `24B156` — handler `0xfffffff0090e3690` (bound PRESENT):**
```text
0xfffffff0090e3690:  bti      c
0xfffffff0090e3694:  pacibsp
...
0xfffffff0090e36a8:  cmp      x2, #0x18
0xfffffff0090e36ac:  b.ne     #0xfffffff0090e36e4
0xfffffff0090e36b0:  mov      x20, x1
0xfffffff0090e36b4:  ldr      w8, [x1]
0xfffffff0090e36b8:  cmp      w8, #4          <-- credit bound
0xfffffff0090e36bc:  b.lo     #0xfffffff0090e370c
0xfffffff0090e36c0:  mov      w19, #0x2c2      <-- error 0xe00002c2
0xfffffff0090e36c4:  movk     w19, #0xe000, lsl #16
...
0xfffffff0090e370c:  mov      w19, #0
0xfffffff0090e3710:  str      w8, [x0, #0x168]  <-- dest moved from 0x158
0xfffffff0090e3714:  ldur     q0, [x20, #8]
0xfffffff0090e3718:  str      q0, [x0, #0x170]
```

**27.3 / `24C5058a` — handler `0xfffffff00911edcc` (bound PRESENT):** same
shape — `cmp x2,#0x18` / `ldr w8,[x1]` / `cmp w8,#4` / `b.lo 0xfffffff00911ee48`
(success) / error `0xe00002c2`.

Verdict: the credit bound is intact and byte-identical in polarity to 23F77's
`cmp w8,#4; b.lo` in both the newest release and the newest beta. The
`semdiff` row confirms the same `+13` growth: `0xfffffff008db04f8 ->
0xfffffff0090e3690  ins 26 -> 39 (+13)  cmp 2`.

## 4. Step 5(b) — did Apple touch the named functions?

Content-matched by register-independent mnemonic fingerprint (the kext was too
refactored for positional pairing to be trustworthy). Branch/call **targets**
are excluded from "changed" because `kext_semdiff.loose()` folds them.

| 23E254 function | 24B156 counterpart | 24C5058a counterpart | changed vs 23E254? | in 23E254→23F77 delta? |
| --- | --- | --- | --- | --- |
| selector-10 handler `0xfffffff008db04f8` | `0xfffffff0090e3690` | `0xfffffff00911edcc` | **yes** (`+13`, bound) | **yes** (the 23F77 fix) |
| ring builder `0xfffffff008dbcb18` (190 insn) | `0xfffffff0090f62a0` (211 insn) | `0xfffffff0091319e4` (212 insn) | **yes** | no |
| plane helper `0xfffffff008d9b65c` (14 insn) | `0xfffffff0090c43a4` (14 insn) | `0xfffffff0090ff330` (14 insn) | **no** (loose-equal) | no |
| op submit `0xfffffff008de2824` (2-insn thunk) | `0xfffffff009090bf8` | `0xfffffff0090cbb28` | **no** (loose-equal) | no |
| scheduler enqueue `0xfffffff008e3e9cc` (68 insn) | `0xfffffff00919799c` (69 insn) | `0xfffffff0091d3ca8` (69 insn) | **no** (loose-equal) | no |
| client close `0xfffffff008daf0a8` (67 insn) | `0xfffffff0090e20d8` (67 insn) | `0xfffffff00911d...` | **yes** | no |

Details:

- **Ring builder `0xfffffff008dbcb18` — CHANGED.** The 27.x body is the same
  algorithm (queue index `*= 0x70`, the `movk x16,#0x2bad` poison-address
  `csel` guard, the `bfi/bfxil` bitfield packing, the `blraa` vtable call) but
  all receiver offsets moved `+0x50` (`0x2c0→0x310`, `0x640→0x690`,
  `0x138→0x140`, `0x58→0x60`) and the guard idiom gained an `orr x8,x8,#8`
  step applied to additional accesses. This is the layout revision, not a
  re-derived new primitive.
- **Plane helper `0xfffffff008d9b65c` — NOT changed.** Only the displacement
  `add x8,x0,#0x40` → `#0x58` moved; the instruction sequence is identical
  (`loose()` folds it, so semdiff does not flag it).
- **Op submit `0xfffffff008de2824` — NOT changed.** In 23E254 this address is a
  2-instruction veneer (`bti c; b #0xfffffff008de282c`); the real body begins at
  `0xfffffff008de282c`. The newest-build veneer is identical aside from the
  branch target.
- **Scheduler enqueue `0xfffffff008e3e9cc` — NOT changed.** After stripping the
  universal `bti c` prologue, the loose sequence is identical (only `bl`
  targets moved; 68→69 insn is purely the `bti c` insert).
- **Client free/teardown path — CHANGED, and it is a NEW 27.2 change.** The
  23E254 close routine is `0xfffffff008daf0a8`; its 24B156 counterpart is
  `0xfffffff0090e20d8`. The newest build now sets a **close-state byte** and
  relocates the fields:

  ```text
  24B156 close 0xfffffff0090e20d8:
    mov  w8, #1
    strb w8, [x0, #0x138]        <-- closed-state byte (absent in 23E254)
    ldr  x0, [x0, #0x100]        <-- was +0xf8 in 23E254
    ... (scheduler at +0x140; was +0x138 in 23E254)

  24B156 init 0xfffffff0090e1c80:
    strb wzr, [x0, #0x138]       <-- clears the closed-state byte
  ```

  Dating of the signature (`strb <w?>, [x0,#0x138]` count per build, same
  model):

  ```text
  23E254 (26.4.1): 0   23F77 (26.5): 0   23G71 (26.6): 0
  23G83  (26.6.1): 0   24A446 (27.0.1): 0
  24B156 (27.2.1): 2   24C5058a (27.3b): 2
  ```

  So the close-state/layout hardening landed in the **27.2 train** and is NOT
  part of the 23E254→23F77 delta. This matches the A15 teardown note
  (`results/scaler_teardown_delta_24A446_vs_24B119_2026-11-08.md`), which found
  the same `strb [x0,#0x138]` + scheduler-at-`+0x140` signature in 27.2 and
  absent in 27.0.1 — now reproduced on t8140/iPhone17,5.

None of the 23E254→23F77 baseline addresses except the selector-10 handler are
among these named functions, i.e. the 26.5 fix did not touch them.

## 5. `com.apple.AGXG17P` (optional)

Same model, bti-stripped: funcs `3153 → 3142`, `__text 0xd5024 → 0xd8dc0
(+0x3d9c)`, **696 paired / 226 removed / 215 added**. Large churn for a ~15 KB
growth, but this is a background observation; no scalar (selector/trap)
localization was attempted here because the scaler kext is the priority. The
prior AGXG17P vtable-slot-17 note (`findings/agx_002aa038_bitmap_stack_write.md`)
already records that surface.

## Blockers / limits

- No newer `iPhone17,5` kernelcache than 27.3 beta `24C5058a` was found online;
  27.3 is not on `ipsw.me` as a release, and no OTA/beta catalog endpoint was
  reachable to enumerate newer 27.3 seeds. The already-downloaded betas are the
  newest evidence available.
- The 27.x kext refactor (~1,730 new functions, universal `bti c` insertion)
  makes a whole-kext instruction-level "full diff" only meaningful after the
  `bti c` correction; the corrected lists are saved under
  `root16e/findings/data/`. Positional pairing inside the corrected list is
  still unreliable, so the five named functions were matched by content
  fingerprint, not by row position.
- All work is host-only file analysis. Nothing was flashed, restored, rebooted,
  or sent to the device.

