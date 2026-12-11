# CVE-2026-112689 — OOB localization on 23E254 (`iPhone17,5`) — 2026-12-01

Target: iPhone 16e (`iPhone17,5`, `t8140`), iOS `26.4.1` / `23E254`.
Work is **static only** over the captured kernelcaches under `lab/kc/`. No flash,
no restore, no reboot, no device memory touched.

Scope of this receipt: localize the exact memory access behind the
CVE-2026-112689 fix, name the array, stride and index, and state what goes
out of bounds on the target build `23E254`.


---

## 0. Result

1. **The claim under test is false.** The `24A446 -> 24B156` AppleAVD function
   that "grew +22 and adds a modulo-7 index computation and bounds compares"
   does **not** add an index computation. The index computation is a
   **modulo 9** reduction that is **already present in the old build**; the
   `24A446 -> 24B156` delta in AppleAVD is a pure **helper-inlining refactor**
   that adds **no new bounds check**. Full dumps in §3.

2. **The fix is not in the AppleAVD decode kext.** The four HEVC
   long-term-reference bounds that the advisory ties to CVE-2026-112689 are
   added to `com.apple.driver.AppleAVE2` (**AVEVideoEncoder**, the *encoder*)
   in build `24B156` (27.2). AppleAVD never gains a
   `num_long_term_ref_pics_sps` / `num_short_term_ref_pic_sets` bound in any
   build from `23E254` through `24B156`. Census in §5.

3. **The guarded memory access** is the encoder's HEVC RPS / LTRP arrays and the
   `saHEVC_SPS[i]` element array (stride `0x1c74` in `24B156`), reached from the
   validation routine `0xfffffff00875d8d4`. On `23E254` those checks are absent;
   an HEVC parameter set with `num_short_term_ref_pic_sets >= 65`,
   `num_long_term_ref_pics_sps >= 17`, or `sps_max_sub_layers_minus1 >= 7`
   passes AVE2 unvalidated. §5–§6.

4. **The decoder access that the prior claim pointed at is already guarded on
   `23E254`.** The 9-entry pool at `ctx+0x3a0`, indexed by `arg1 mod 9`, cannot
   go out of bounds by construction; the copy that follows is clamped to 64 and
   capacity-checked. §4.

Standing verdict unchanged: `kread backend: NONE`, `kwrite backend: NONE`.

---

## 1. Method and artifacts

Builds compared (all `iPhone17,5`):

| tag | iOS | path | AVD version | AVE2 funcs |
| --- | --- | --- | --- | --- |
| `23E254` | 26.4.1 | `lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5` | AppleAVD 960 | 2782 |
| `23F77` | 26.5 | `lab/kc/26.5/...` | AppleAVD 960 | — |
| `23G71` | 26.6 | `lab/kc/26.6/...` | AppleAVD 962 | — |
| `23G83` | 26.6.1 | `lab/kc/26.6.1/.../kernelcache.release.v59` | AppleAVD 962 | — |
| `24A446` | 27.0.1 | `lab/kc/27.0.1/...` | AppleAVD 993.1 | 2995 |
| `24B156` | 27.2.1 | `lab/kc/27.2.1/...` | AppleAVD 995 | 2998 |

Tools: `lab/kc/kext_semdiff.py` (loose alignment), `lab/kc/avd112689_dump.py`
(dump / find by opcode sequence), `lab/kc/avd112689_pair.py` (immediates-preserved
pair diff), `lab/kc/avd112689_constdiff.py` (relocation-invariant constant diff),
`lab/kc/avd112689_strref.py` (string and code xref finder), and the new
`lab/kc/avd112689_ave2_bounds.py` (finds functions that gained a bound immediate).
`lab/kext_callers.py` maps file offset <-> VA and sections.

Safe address disclaimer: every `0xfffffff0...` value below is a **runtime VA** as
mapped by `kext_regions` for the named build. It is not a file offset.

---

## 2. Claim under test, and the verdict

The claim (from the earlier `ave_avd_disp_deltas_2026-12-01.md` §3):

> the only [24A446->24B156 AVD] function with real code growth is
> `0xfffffff0086ac850 -> 0xfffffff0086d6df0` (272 -> 294, +22), which adds a
> modulo-7 index computation and bounds compares around a table access
> (`umull/lsr/add/sub/ubfiz` then `cmp ... ; csel`), consistent with a newly
> range-checked reference-array index.

Verdict, from the dumps in §3:

| sub-claim | verdict | evidence |
| --- | --- | --- |
| it is the only function with code growth | true in the semdiff sense (+22 vs `-21` companion) | §3.0 |
| it adds a modulo-7 index | **false** | the reduction is mod **9** (`0x38e38e39`, `lsr #33`, `add w,w,w lsl#3`, `sub`) and is byte-identical in the old helper `0xfffffff0086acc90` §3.2 |
| it adds bounds compares | **false** | the `(off+len) <= cap` compare and the `min(len,64)` clamp are byte-identical in the old code; they only move from the helper into the caller §3.1–§3.2 |

The `+22 / -21` pair is a straightforward inlining: the caller absorbed the
helper's body, and a handful of struct offsets shifted by 8 bytes. No index
computation and no bound are new.

---

## 3. The 24A446 -> 24B156 AppleAVD delta, dumped

### 3.0 kext_semdiff (`/tmp/avd_semdiff.txt`)

```
com.apple.driver.AppleAVD: funcs 2328 -> 2328, __text 0x68a14 -> 0x68a1c (+0x8)
sequence-changed functions: 23 paired, 0 removed, 0 added
  ...
  0xfffffff0086ac850 -> 0xfffffff0086d6df0  ins 272 -> 294 (+22)  cmp 16
  0xfffffff0086acc90 -> 0xfffffff0086d7288  ins 35 -> 14 (-21)  cmp 2
```

`+0x8` bytes of `__text`, 23 paired functions, and exactly one growth pair. The
`avd112689_constdiff.py` run over the whole kext (post sign-mask fix) reports only
9 constant-different functions and **every** count is `N -> N`; all deltas are
`mov` struct offsets, e.g. `mov:0xe580 -> mov:0xe500`, `mov:0xe30 -> mov:0xe3c`.
No constant is added or removed. That alone refutes "adds bounds compares".

### 3.1 NEW caller `0xfffffff0086d6df0` — the added block

```
    57  0xfffffff0086d6ed4  910e8289  add      x9, x20, #0x3a0
    58  0xfffffff0086d6ed8  5291c72a  mov      w10, #0x8e39
    59  0xfffffff0086d6edc  72a71c6a  movk     w10, #0x38e3, lsl #16
    60  0xfffffff0086d6ee0  9baa7eaa  umull    x10, w21, w10
    61  0xfffffff0086d6ee4  d361fd4a  lsr      x10, x10, #0x21
    62  0xfffffff0086d6ee8  0b0a0d4a  add      w10, w10, w10, lsl #3
    63  0xfffffff0086d6eec  4b0a02aa  sub      w10, w21, w10
    64  0xfffffff0086d6ef0  d37d7d4a  ubfiz    x10, x10, #3, #0x20
    65  0xfffffff0086d6ef4  eb2ac15f  cmp      x10, w10, sxtw
    66  0xfffffff0086d6ef8  8b2ac12b  add      x11, x9, w10, sxtw
    67  0xfffffff0086d6efc  8b0a0130  add      x16, x9, x10
    68  0xfffffff0086d6f00  f2e575b0  movk     x16, #0x2bad, lsl #48
    69  0xfffffff0086d6f04  9a90016b  csel     x11, x11, x16, eq
    70  0xfffffff0086d6f08  a9097fe8  stp      x8, xzr, [sp, #0x90]
    71  0xfffffff0086d6f0c  b94d8368  ldr      w8, [x27, #0xd80]
    72  0xfffffff0086d6f10  b94d8778  ldr      w24, [x27, #0xd84]
    73  0xfffffff0086d6f14  f9400169  ldr      x9, [x11]
    74  0xfffffff0086d6f18  f900017f  str      xzr, [x11]
    75  0xfffffff0086d6f1c  b94e336a  ldr      w10, [x27, #0xe30]
    76  0xfffffff0086d6f20  3500006a  cbnz     w10, #0xfffffff0086d6f2c
    77  0xfffffff0086d6f24  b94aa74a  ldr      w10, [x26, #0xaa4]
    78  0xfffffff0086d6f28  350001aa  cbnz     w10, #0xfffffff0086d6f5c
    79  0xfffffff0086d6f2c  b4000189  cbz      x9, #0xfffffff0086d6f5c
    80  0xfffffff0086d6f30  2b18010a  adds     w10, w8, w24
    81  0xfffffff0086d6f34  54000142  b.hs     #0xfffffff0086d6f5c
    82  0xfffffff0086d6f38  b9402d2b  ldr      w11, [x9, #0x2c]
    83  0xfffffff0086d6f3c  6b0b015f  cmp      w10, w11
    84  0xfffffff0086d6f40  540000e8  b.hi     #0xfffffff0086d6f5c
    85  0xfffffff0086d6f44  f9400529  ldr      x9, [x9, #8]
    86  0xfffffff0086d6f48  7101031f  cmp      w24, #0x40
    87  0xfffffff0086d6f4c  5280080a  mov      w10, #0x40
    88  0xfffffff0086d6f50  1a8a3301  csel     w1, w24, w10, lo
    89  0xfffffff0086d6f54  8b080120  add      x0, x9, x8
    90  0xfffffff0086d6f58  940055f5  bl       #0xfffffff0086ec72c
```

Insns 57–69 are the mod-9 lookup (`0x38e38e39`, `lsr #33`, `add w,w,w lsl #3`,
`sub`, `ubfiz #3`) that the OLD helper at `0xfffffff0086acc90` performed — moved,
not created. Insns 86–88 are the `min(len, 64)` clamp, also moved.

### 3.2 OLD helper `0xfffffff0086acc90` (35 insns) and NEW helper `0xfffffff0086d7288` (14 insns)

```
# OLD 0xfffffff0086acc90
     1  mov      w8, #0x5abc
     2  add      x8, x0, x8
     3  ldr      w8, [x8]
     4  and      w8, w8, #0xfffffffd
     5  cmp      w8, #1
     6  b.ne     ...
     7  add      x8, x0, #0x3a0
     8  mov      w9, #0x8e39
     9  movk     w9, #0x38e3, lsl #16
    10  umull    x9, w3, w9
    11  lsr      x9, x9, #0x21
    12  add      w9, w9, w9, lsl #3
    13  sub      w9, w3, w9
    14  ubfiz    x9, x9, #3, #0x20
    15  cmp      x9, w9, sxtw
    16  add      x10, x8, w9, sxtw
    17  add      x16, x8, x9
    18  movk     x16, #0x2bad, lsl #48
    19  csel     x10, x10, x16, eq
    20  ldr      x8, [x10]
    21  str      xzr, [x10]
    22  cbz      x8, ...
    23  adds     w9, w1, w2
    24  b.hs     ...
    25  ldr      w10, [x8, #0x2c]
    26  cmp      w9, w10
    27  b.ls     ...
    28  ret
    29  ldr      x8, [x8, #8]
    30  add      x0, x8, w1, uxtw
    31  cmp      w2, #0x40
    32  mov      w8, #0x40
    33  csel     w1, w2, w8, lo
    34  b        #0xfffffff0086c2184        ; memcpy stub (AVD __auth_stubs)
```

```
# NEW 0xfffffff0086d7288
     1  cbz      x1, ...
     2  adds     w8, w2, w3
     3  b.hs     ...
     4  ldr      w9, [x1, #0x2c]
     5  cmp      w8, w9
     6  b.ls     ...
     7  ret
     8  ldr      x8, [x1, #8]
     9  add      x0, x8, w2, uxtw
    10  cmp      w3, #0x40
    11  mov      w8, #0x40
    12  csel     w1, w3, w8, lo
    13  b        #0xfffffff0086ec72c        ; memcpy stub (AVD __auth_stubs)
```

The OLD helper already contains **all** guards: the mod-9 index, the poison
`csel` (index-in-range guard), the `(w1+w2) <= [ptr+0x2c]` capacity check, and the
`min(w2,64)` clamp. The NEW helper is the same body minus the pool lookup, which
the caller inlined. Nothing about the bounds is new.

---

## 4. Target-side localization: the AppleAVD access on `23E254`

The prior claim pointed at a reference-array index in the AVD decoder. That
access exists on the target at:

| what | 23E254 VA |
| --- | --- |
| caller (does the pool lookup + copy) | `0xfffffff0084b6648` (270 insns) |
| helper (does pool lookup, called by the caller) | `0xfffffff0084b6a80` (35 insns) |

### 4.1 Derived array / stride / index (target `23E254`)

From the target helper `0xfffffff0084b6a80`, verbatim:

```
     0  0xfffffff0084b6a80  d503245f  bti      c
     1  0xfffffff0084b6a84  528b5788  mov      w8, #0x5abc
     2  0xfffffff0084b6a88  8b080008  add      x8, x0, x8
     3  0xfffffff0084b6a8c  b9400108  ldr      w8, [x8]
     4  0xfffffff0084b6a90  121e7908  and      w8, w8, #0xfffffffd
     5  0xfffffff0084b6a94  7100051f  cmp      w8, #1
     6  0xfffffff0084b6a98  540002c1  b.ne     #0xfffffff0084b6af0
     7  0xfffffff0084b6a9c  910e8008  add      x8, x0, #0x3a0        <-- array base = ctx + 0x3a0
     8  0xfffffff0084b6aa0  5291c729  mov      w9, #0x8e39
     9  0xfffffff0084b6aa4  72a71c69  movk     w9, #0x38e3, lsl #16
    10  0xfffffff0084b6aa8  9ba97c69  umull    x9, w3, w9
    11  0xfffffff0084b6aac  d361fd29  lsr      x9, x9, #0x21
    12  0xfffffff0084b6ab0  0b090d29  add      w9, w9, w9, lsl #3
    13  0xfffffff0084b6ab4  4b090069  sub      w9, w3, w9            <-- index = w3 mod 9
    14  0xfffffff0084b6ab8  d37d7d29  ubfiz    x9, x9, #3, #0x20      <-- stride = 8 bytes
    15  0xfffffff0084b6abc  eb29c13f  cmp      x9, w9, sxtw
    16  0xfffffff0084b6ac0  8b29c10a  add      x10, x8, w9, sxtw
    17  0xfffffff0084b6ac4  8b090110  add      x16, x8, x9
    18  0xfffffff0084b6ac8  f2e575b0  movk     x16, #0x2bad, lsl #48
    19  0xfffffff0084b6acc  9a90014a  csel     x10, x10, x16, eq     <-- poison unless eq
    20  0xfffffff0084b6ad0  f9400148  ldr      x8, [x10]             <-- LOAD pool[idx]
    21  0xfffffff0084b6ad4  f900015f  str      xzr, [x10]            <-- STORE 0 (latch)
    22  0xfffffff0084b6ad8  b40000c8  cbz      x8, #0xfffffff0084b6af0
    23  0xfffffff0084b6adc  2b020029  adds     w9, w1, w2
    24  0xfffffff0084b6ae0  54000082  b.hs     #0xfffffff0084b6af0
    25  0xfffffff0084b6ae4  b9402d0a  ldr      w10, [x8, #0x2c]      <-- capacity
    26  0xfffffff0084b6ae8  6b0a013f  cmp      w9, w10
    27  0xfffffff0084b6aec  54000049  b.ls     #0xfffffff0084b6af4
    28  0xfffffff0084b6af0  d65f03c0  ret
    29  0xfffffff0084b6af4  f9400508  ldr      x8, [x8, #8]          <-- buffer
    30  0xfffffff0084b6af8  8b214100  add      x0, x8, w1, uxtw      <-- dst = buffer + off
    31  0xfffffff0084b6afc  7101005f  cmp      w2, #0x40
    32  0xfffffff0084b6b00  52800808  mov      w8, #0x40
    33  0xfffffff0084b6b04  1a883041  csel     w1, w2, w8, lo        <-- len = min(len,64)
    34  0xfffffff0084b6b08  14868866  b        #0xfffffff00a658ca0   <-- memcpy (com.apple.kernel __hib_text)
```

Derived on the target:

- **array base** = `ctx + 0x3a0` (ctx = arg0)
- **element size** = `8` (`ubfiz x9, x9, #3`)
- **element count** = **9** (the magic `0x38e38e39` with `lsr #33` is `x mod 9`)
- **index** = `arg1 mod 9` (w3 = arg1)
- **access** = 8-byte `LOAD` of a pool pointer, then an 8-byte `STORE` of zero
  (`str xzr, [x10]`); followed by a guarded copy into `[pool_ptr+8] + off`,
  length `min(len, 64)`, after `(off+len) <= [pool_ptr+0x2c]`.

### 4.2 Target-side VA showing the guard is present, not missing

On `23E254` the pool index is bounded by the modulo **before** the load. The
element address is `base + (arg1 mod 9) * 8`, and `(arg1 mod 9) ∈ [0,8]`; the
`csel` with the `0x2bad` high-half poison makes a mis-scaled index fault rather
than read. So this access **cannot** go out of bounds, on `23E254` or on any
other build: the guard was never added because it was always there.

The caller `0xfffffff0084b6648` reaches the helper at insn 63
(`bl #0xfffffff0084b6a80`) and passes `x2 = [x27+0xd84]`, `x3 = w21`, i.e. the
length and the index. The gate in the caller is
`[x27+0xe30] != 0 → call helper`, else `[x27+0xe34] == 0 → call helper`.
This is the pre-refactor form; `24A446` is identical except for the helper call.

Conclusion for §4: the access implied by the claim is a **bounded 9-entry
pointer pool**, not a missing-bound array. There is no decoder-side missing
guard here.

---

## 5. Where the CVE-2026-112689 fix actually is: `com.apple.driver.AppleAVE2`

### 5.1 The assert strings are AVE2, not AVD

The four bounds come from these `__cstring` asserts, which exist **only** in
`24B156`. Attributing by section (definitive, from `kext_regions`):

```
24B156  0xfffffff007300bf5  com.apple.driver.AppleAVE2 __cstring  "sps_max_sub_layers_minus1 < 7"
24B156  0xfffffff007300c2b  com.apple.driver.AppleAVE2 __cstring  "num_long_term_ref_pics_sps <= 16"
24B156  0xfffffff007300dd6  com.apple.driver.AppleAVE2 __cstring  "num_short_term_ref_pic_sets < 65"
```

The earlier receipt's §3 claimed these live in
`com.apple.driver.AppleAVD __os_log`. That attribution is **wrong**: AVD's
`__cstring`/`__os_log` end at `0xfffffff0071a82c8`/`0xfffffff00719fd40`, while
`0xfffffff007300bf5` lies inside AVE2 `__cstring`
(`0xfffffff0072e9500 .. 0xfffffff007332770`). A whole-image `grep` finds exactly
one copy of each string, in AVE2. There is no AVD copy.

### 5.2 Whole-kext census of the bound constants

Count of `cmp/cmn #N` instructions in each kext's `__text`:

```
com.apple.driver.AppleAVD   #0x6  #0x7  #0x10  #0x11  #0x40  #0x41
  23E254                     34    25    18     1     36     2
  23F77                      34    25    18     1     36     2
  23G71                      34    25    18     1     36     2
  23G83                      34    25    18     1     36     2
  24A446                     28    25    18     1     36     3     (the +1 is an "initialize" assert, not HEVC)
  24B156                     28    25    18     1     37     3     (the +1 is the inlined min(len,64) of §3)

com.apple.driver.AppleAVE2  #0x6  #0x7  #0x10  #0x11  #0x40  #0x41
  23E254                    110    60    56     18     47     0
  23F77                     110    60    56     18     47     0
  23G71                     110    60    56     19     47     0
  23G83                     110    60    56     19     47     0
  24A446                    105    68    55     20     47     0
  24B156                    116    70    61     26     50     7
```

The HEVC long-term bound `num_short_term_ref_pic_sets < 65` is `cmp ... #0x41`
(accept `< 0x41`). Its count is **0 in every build through `24A446` and 7 in
`24B156`**, all inside AVE2. The decoder AVD never uses it. This is the
fingerprint of the fix.

### 5.3 The fix function, localized

`lab/kc/avd112689_ave2_bounds.py` pairs AVE2 functions by loose body and reports
which gained a bound immediate. Seven functions gained one:

```
0xfffffff00873292c -> 0xfffffff00875d1d8   gained {0x10}
0xfffffff008732d80 -> 0xfffffff00875d8d4   gained {0x6,0x7,0x10,0x11,0x40,0x41}
0xfffffff008733324 -> 0xfffffff00875e6c8   gained {0x40,0x41}
0xfffffff0087340c4 -> 0xfffffff00875fa10   gained {0x6,0x10,0x11,0x41}
0xfffffff0087343d4 -> 0xfffffff0087604d8   gained {0x6,0x10,0x11,0x41}
0xfffffff0087348a8 -> 0xfffffff00876108c   gained {0x6,0x10,0x11,0x41}
0xfffffff0087f0ca8 -> 0xfffffff00881edd4   gained {0x6}
```

The primary function is `0xfffffff008732d80` (24A446, 361 insns, **zero** bound
sites) -> `0xfffffff00875d8d4` (24B156, 893 insns). Same entry: both open with
`ldr w8, [x1, #0x64]; sub w8, w8, #1; cmp w8, #2`. Verbatim NEW checks:

```
# scalar checks
   251  0xfffffff00875dcc0  b9588a88  ldr      w8, [x20, #0x1888]      ; sps_max_sub_layers_minus1
   252  0xfffffff00875dcc4  7100191f  cmp      w8, #6
   253  0xfffffff00875dcc8  54001888  b.hi     ...                     ; < 7
   254  0xfffffff00875dccc  b967fa88  ldr      w8, [x20, #0x27f8]
   255  0xfffffff00875dcd0  71003d1f  cmp      w8, #0xf
   256  0xfffffff00875dcd4  54001828  b.hi     ...
   257  0xfffffff00875dcd8  b96c1288  ldr      w8, [x20, #0x2c10]      ; num_long_term_ref_pics_sps
   258  0xfffffff00875dcdc  7100411f  cmp      w8, #0x10
   259  0xfffffff00875dce0  540017c8  b.hi     ...                     ; <= 16
   264  0xfffffff00875dcf4  b967f688  ldr      w8, [x20, #0x27f4]
   265  0xfffffff00875dcf8  7100fd1f  cmp      w8, #0x3f
   266  0xfffffff00875dcfc  540016e2  b.hs     ...
   268  0xfffffff00875dd04  394002c8  ldrb     w8, [x22]
   269  0xfffffff00875dd08  7101051f  cmp      w8, #0x41              ; num_short_term_ref_pic_sets
   270  0xfffffff00875dd0c  54002702  b.hs     ...                     ; < 65
```

```
# per-element array validation (Loop A), stride 0x1c74
   611  0xfffffff00875e260  52838e88  mov      w8, #0x1c74
   613  0xfffffff00875e268  9b087eca  mul      x10, x22, x8
   614  0xfffffff00875e26c  8b0a0357  add      x23, x26, x10          ; &saHEVC_SPS[i]
   615  0xfffffff00875e270  b9400aea  ldr      w10, [x23, #8]         ; .sps_max_sub_layers_minus1
   616  0xfffffff00875e274  7100195f  cmp      w10, #6
   617  0xfffffff00875e278  54000548  b.hi     ...                     ; < 7
   618  0xfffffff00875e27c  b95b2eea  ldr      w10, [x23, #0x1b2c]    ; .num_long_term_ref_pics_sps
   619  0xfffffff00875e280  7100455f  cmp      w10, #0x11
   620  0xfffffff00875e284  540004e2  b.hs     ...                     ; <= 16

# per-element array validation (Loop B), stride 0x2180
   628  0xfffffff00875e2a4  52843009  mov      w9, #0x2180
   630  0xfffffff00875e2ac  9b097ecb  mul      x11, x22, x9
   631  0xfffffff00875e2b0  8b0b0117  add      x23, x8, x11
   632  0xfffffff00875e2b4  b9406aeb  ldr      w11, [x23, #0x68]
   633  0xfffffff00875e2b8  7104017f  cmp      w11, #0x100
   634  0xfffffff00875e2bc  54000ba8  b.hi     ...
   638  0xfffffff00875e2cc  b9613eeb  ldr      w11, [x23, #0x213c]
   639  0xfffffff00875e2d0  7100157f  cmp      w11, #5
   640  0xfffffff00875e2d4  54000ae8  b.hi     ...

# RPS checks
   646  0xfffffff00875e2ec  b9400108  ldr      w8, [x8]               ; num_short_term_ref_pic_sets
   647  0xfffffff00875e2f0  7101011f  cmp      w8, #0x40
   648  0xfffffff00875e2f4  540012cc  b.gt     ...                     ; <= 64
   650  0xfffffff00875e2fc  29402528  ldp      w8, w9, [x9]
   651  0xfffffff00875e300  0b080128  add      w8, w9, w8             ; num_long_term_sps + num_long_term_pics
   652  0xfffffff00875e304  7100451f  cmp      w8, #0x11
   653  0xfffffff00875e308  5400122a  b.ge     ...                     ; <= 16
```

Failure branches to the assert message at `0xfffffff00875e54c`, which logs the
`__cstring` from §5.1. The same routine, in `24A446` (`0xfffffff008732d80`),
contains **no** `cmp #0x6/#0x7/#0x10/#0x11/#0x40/#0x41` at all (grep: zero
matches), and in `23E254` the whole AVE2 kext has `cmp #0x41` count `0`.

---

## 6. What becomes out of bounds on `23E254`

Because the fix is **encoder-side**, the arrays that the fix protects are AVE2's
arrays, not anything in AVD:

| array (in AVE2) | how it is indexed | capacity that the fix enforces | `23E254` |
| --- | --- | --- | --- |
| RPS short-term set array | `num_short_term_ref_pic_sets` | `< 65` (64 entries) | check absent |
| LTRP entry array | `num_long_term_ref_pics_sps` | `<= 16` (16 entries) | check absent |
| combined LTRP use | `num_long_term_sps + num_long_term_pics` | `<= 16` | check absent |
| `saHEVC_SPS[]` (stride `0x1c74`) | element loop `i` | per-element `sps_max_sub_layers_minus1 < 7`, `num_long_term_ref_pics_sps <= 16` | check absent |
| secondary param array (stride `0x2180`) | element loop `i` | per-element field ranges | check absent |

On `23E254` a crafted HEVC parameter set with
`num_short_term_ref_pic_sets >= 65`, or `num_long_term_ref_pics_sps >= 17`, or
`sps_max_sub_layers_minus1 >= 7`, is **accepted** by the encoder's parameter-set
path; the array that the count indexes is sized for the accepted maximum, so the
count is what overruns it. This is the concrete out-of-bounds condition that
build `24B156` removes and that `23E254` (and `23F77`/`23G71`/`23G83`/`24A446`)
still carry.

For the **decoder** (`AppleAVD`), the target's only reference-array index near
the claim is the 9-entry pool of §4, bounded by `mod 9`. No decoder-side
out-of-bounds is demonstrated on `23E254`.

Note on the target's AVE2 layout: `23E254`'s AVE2 has no `mov ..., #0x1c74` at
all, so the encoder struct stride differs between 26.4.1 and 27.x. The
best-similarity counterpart of the fixed routine in `23E254` is
`0xfffffff00851d260` (359 insns, ratio 0.94); it contains none of the four
check constants. It is reported as a **candidate** counterpart, not an exact
relocation, because the 26.4.1 struct offsets differ (`x1+0x2df8` vs `x1+0x64`).

---

## 7. What is established, and what is not

**Established (from real disassembly and byte census):**

- The `24A446 -> 24B156` AppleAVD function `0xfffffff0086ac850 -> 0xfffffff0086d6df0`
  does **not** add a modulo-7 index or a bounds compare. Its +22 block is a
  **modulo-9** pool lookup that already exists in the old helper
  `0xfffffff0086acc90`; the pair is helper inlining. The only new AVD `cmp #0x40`
  is the moved `min(len,64)` clamp.
- The `mod-9` formula is confirmed by the magic constant `0x38e38e39`, `lsr #33`,
  `add w,w,w lsl #3`, `sub`.
- On the target `23E254`, that decoder access is the 9-entry pointer pool at
  `ctx+0x3a0`, `LOAD`+`STORE` at index `arg1 mod 9`, stride 8; it is bounded.
- The four HEVC long-term bounds live in `com.apple.driver.AppleAVE2`, appear
  only in `24B156`, and are localized to `0xfffffff00875d8d4` (plus six
  companions). `cmp #0x41` count in AVE2 goes `0 -> 7`.
- AppleAVD never gains a long-term-reference bound: full census across six
  builds.

**Not established / open:**

- No runtime effect. No crafted stream was submitted for the encoder path; no
  panic or memory corruption was observed. This receipt is static localization
  only.
- The `23E254` AVE2 counterpart of the fixed routine is a similarity candidate
  (`0xfffffff00851d260`), not an exact relocation; the 26.4.1 struct stride
  differs from 27.x, so the exact target VA is **not** pinned.
- Whether the encoder path is reachable from a sandboxed app is unresolved here.
  The earlier reachability split still stands: `AppleAVE2UserClient` is not
  app-openable, so the vulnerable encode path needs an encode flow, not the
  decode flow that `hevc_guard_only_2026-12-01.md` exercised. The prior session's
  claim that the decoder "is the app-reachable half" rested on the now-corrected
  ownership of the string; re-deriving decoder reachability for a *decoder*
  defect is still open, but no decoder defect was found.
- No decoder-side out-of-bounds was localized, because none was found in the fix
  window.

---

## 8. Reproduction

```sh
cd /path/to/sptm-lab
O=lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5
N=lab/kc/27.2.1/24B156__iPhone17,5/kernelcache.release.iPhone17,5
T=lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5

# the refuted AVD claim
~/pwnenv/bin/python lab/kc/kext_semdiff.py $O $N com.apple.driver.AppleAVD --show 0
~/pwnenv/bin/python lab/kc/avd112689_dump.py dump $O com.apple.driver.AppleAVD 0xfffffff0086ac850 | sed -n '57,90p'
~/pwnenv/bin/python lab/kc/avd112689_dump.py dump $O com.apple.driver.AppleAVD 0xfffffff0086acc90

# the target access
~/pwnenv/bin/python lab/kc/avd112689_dump.py dump $T com.apple.driver.AppleAVD 0xfffffff0084b6a80

# the real fix
~/pwnenv/bin/python lab/kc/avd112689_ave2_bounds.py $O $N com.apple.driver.AppleAVE2 \
    --bounds 0x10,0x11,0x40,0x41,0x6,0x7
~/pwnenv/bin/python lab/kc/avd112689_dump.py dump $N com.apple.driver.AppleAVE2 0xfffffff00875d8d4
~/pwnenv/bin/python lab/kc/avd112689_strref.py $N com.apple.driver.AppleAVE2 "num_short_term_ref_pic_sets"
```

