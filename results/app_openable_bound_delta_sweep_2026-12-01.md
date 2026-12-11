<!--
[INPUT]: depends on the six iPhone17,5 kernelcaches under lab/kc/ (23E254 target
         plus 23F77/23G71/23G83/24A446/24B156), on lab/kc/bounddelta_sweep.py,
         lab/kc/bounddelta_reduce.py, lab/kc/bounddelta_evidence.py,
         lab/kc/bounddelta_show.py and lab/kc/kext_semdiff.py, and on the two
         app-openable censuses (results/svcscan_openable_24A446.txt and the
         device census recorded in reports/scaler_cve_2026_43655_status.md §8).
[OUTPUT]: the app-openable kext list with its source receipt, a per-kext
          kept-function table with insert summary and first-fix build, the
          classifier evidence behind each kept guard, and a top-3 shortlist
          ranked by app-openable reach x guard quality.
[POS]: the consuming receipt for root16e/leads.md row 9 ("app-openable
       bound-delta sweep"); it turns the sweep JSON into a ranked candidate
       list. It is a static localization only and claims no primitive.
-->

# App-openable bound-delta sweep — 23E254 vs the five newer iPhone17,5 builds

Date: 2026-12-01
Target: iPhone 16e (`iPhone17,5`, `t8140`), iOS `26.4.1` / build `23E254`.
Action: **static only**. No flash, restore, reboot, update, or device touch. All
work is over the captured kernelcaches under `lab/kc/`.


## 0. Result in one screen

Twenty-two kexts were swept from `23E254` to all five newer builds. After
dropping relocations, loop counters, PAC-return epilogues, and the global
27.0.1 recompile wave, **seven kexts carry a real new bound/overflow guard or
trap that is absent on the target**. Ranked by app-openable reach × guard
quality:

| # | kext | t8140 openable reach | first fix | guard |
|---|---|---|---|---|
| 1 | `com.apple.driver.AppleM2ScalerCSCDriver` | `[0-7]`, 8 types + recovered 12-sel table | `23F77` 26.5 | targeted input-field bound, error `0xe00002c2` |
| 2 | `com.apple.driver.AppleJPEGDriver` | `[0-7]`, 8 types + recovered 10-sel table | `23G71` 26.6 | bounds-safety index/length instrumentation in the parser |
| 3 | `com.apple.AGXG17P` | `[1]`, 1 type (function reach unproven) | `23F77` 26.5 | full index+mul+overflow+range chain |
| 4 | `com.apple.driver.AppleH16ANEInterface` | `[1,4]` + `[1]`, 4 recovered tables | `23G71` 26.6 | table-index bound `cmp #3` |
| 5 | `com.apple.driver.AppleM68Buttons` | `[2]`, no dispatch table found | `23G83` 26.6.1 | length bounds + panic assert |
| 6 | `com.apple.iokit.IOSurface` | `[0]`, 60 selectors | `23G71` 26.6 | list-unlink integrity + lifecycle flag |
| 7 | `com.apple.iokit.IOHIDFamily` | `[2]`, several tables | `23F77` 26.5 | vtable `ptrauth` check (`brk #0xc472`) |

Top-3 shortlist: **`AppleM2ScalerCSCDriver`**, **`AppleJPEGDriver`**,
**`com.apple.AGXG17P`** (see §8).

Standing verdict unchanged: `kread backend: NONE`, `kwrite backend: NONE`,
`target proof: CLOSED`. No primitive is claimed. No device memory was touched.

---

## 1. App-openable set and its source receipt

### 1.1 The authoritative census is the t8140 one

The 21-class census in `results/svcscan_openable_24A446.txt` was measured on
**iPhone14,6 / A15 / t8110** (`24A446`), not on the `t8140` target. A second,
same-model census exists and is the one this sweep keys off:

`reports/scaler_cve_2026_43655_status.md` §8 — *"App-reachable surface on
23E254 (device census, 2026-11-30)"*, `svcscan` on the connected iPhone 16e:
`1157 nodes, 308 classes, 18 openable services`:

```
AGXAcceleratorG17P [1]        AppleM2ScalerCSCDriver [0-7]
AHSTemperatureReporter [2]    AppleM68Buttons [2]
AOPTouchHIDDriver [2]         AppleProxHIDEventDriver [2]
AppleARMPMUPowerSensor [2]    AppleSPUHIDDriver [2]
AppleARMPMUTempSensor [2]     AppleSPUVD6287 [2]
AppleCLCD2 [0-7]              H11ANEIn [1,4]
AppleEmbeddedNVMeTemperatureSensor [2]  H1xANELoadBalancer [1]
AppleJPEGDriver [0-7]         IOHIDEventDriver [2]
AppleKeyStore [0-7]           IOSurfaceRoot [0]
```

The A15 census is a superset for classes that also exist on t8140, and it adds
`AppleMesaShim` / `AppleICA60` / `AppleSPUButtonDriver` / `AppleSPUCT709` /
`AppleSPUMesaDriver` / `AppleUserHIDEventService`, which do not open on the
t8140 device (or do not exist in it — see §1.3).

### 1.2 Class → resident kext, confirmed against the 23E254 image

Every openable class name was located in the target image with
`lab/kext_callers.py:kext_regions()` and attributed to its owning kext by file
offset. Hits are *string* occurrences of the class name in the owning kext's
region:

| openable class [types] | owner kext in `23E254` (hits) |
|---|---|
| `AGXAcceleratorG17P [1]` | `com.apple.AGXG17P` (6) |
| `AHSTemperatureReporter [2]` | `com.apple.driver.AppleHapticsSupportLEAP` (2) |
| `AOPTouchHIDDriver [2]` | `com.apple.driver.AOPTouchKext` (6) |
| `AppleARMPMUPowerSensor [2]` | `com.apple.driver.AppleEmbeddedTempSensor` (2) |
| `AppleARMPMUTempSensor [2]` | `com.apple.driver.AppleEmbeddedTempSensor` (2) |
| `AppleCLCD2 [0-7]` | `com.apple.driver.AppleMobileDispH17P-DCP` (2) |
| `AppleEmbeddedNVMeTemperatureSensor [2]` | `com.apple.iokit.IONVMeFamily` (4) |
| `AppleJPEGDriver [0-7]` | `com.apple.driver.AppleJPEGDriver` (571) |
| `AppleKeyStore [0-7]` | `com.apple.driver.AppleSEPKeyStore` (23) |
| `AppleM2ScalerCSCDriver [0-7]` | `com.apple.driver.AppleM2ScalerCSCDriver` (12) |
| `AppleM68Buttons [2]` | `com.apple.driver.AppleM68Buttons` (11) |
| `AppleProxHIDEventDriver [2]` | `com.apple.driver.AppleProxDriver` (2) |
| `AppleSPUHIDDriver [2]` | `com.apple.driver.AppleSPU` (12) |
| `AppleSPUVD6287 [2]` | `com.apple.driver.AppleALSColorSensor` (6) |
| `H11ANEIn [1,4]` | `com.apple.driver.AppleH16ANEInterface` (41) |
| `H1xANELoadBalancer [1]` | `com.apple.driver.AppleH16ANEInterface` (6) |
| `IOHIDEventDriver [2]` | `com.apple.iokit.IOHIDFamily` (3) |
| `IOSurfaceRoot [0]` | `com.apple.iokit.IOSurface` (24) |

### 1.3 Name-mismatch caveats (stated, not guessed)

- The `24A446` (A15) map names `AGXG14P`, `AppleH11ANEInterface`,
  `AppleMobileDispH14P-DCP`. **On t8140 the resident names are `AGXG17P`,
  `AppleH16ANEInterface`, `AppleMobileDispH17P-DCP`.** All analysis below uses
  the t8140 names.
- `AppleMesaShim` has **0 hits** in the t8140 `23E254` image, so the A15
  `AppleMesaShim → IOBiometricFamily` row has no t8140 counterpart and is
  dropped.
- `AppleSPUVD6287` is owned by `com.apple.driver.AppleALSColorSensor` on t8140
  (not by `AppleSPU`); `AOPTouchHIDDriver` is owned by
  `com.apple.driver.AOPTouchKext` (a kext the original 22-kext set omitted).
- `AppleUserHIDEventService` is an `IOHIDFamily` class but is not in the t8140
  openable list; `IOHIDEventDriver` is.

### 1.4 The sweep set actually used

`/tmp/bd_kexts.txt` (22 kexts, from the A15 map) **plus two t8140-only kexts
added this pass** (`com.apple.driver.AOPTouchKext`,
`com.apple.driver.AppleALSColorSensor`). The A15-derived set over-covers t8140:
it includes `AppleTemperatureSensor` (`AppleICA60`), `IOBiometricFamily`
(`AppleMesaShim`), `AppleSmartIO2`, `AppleSMC`, `AppleStockholmControl`,
`AppleARMPMU`, none of which is app-openable on t8140. Those rows are kept in
the table only as controls and are marked *(not t8140-openable)*.

---

## 2. Method

- Diff engine `lab/kc/kext_semdiff.py` (body-hash alignment, loose
  normalisation). Kept pair = NEW side has a non-empty inserted run.
- Sweep driver `lab/kc/bounddelta_sweep.py`; per-function verdict from
  `classify()` (§4).
- Reducer `lab/kc/bounddelta_reduce.py` (per VA, earliest build with the
  largest net insert).
- Evidence producer `lab/kc/bounddelta_evidence.py` — prints the literal
  inserted instructions (real immediates, branch targets) for every kept
  function by first-fix build. Output: `/tmp/bd_evidence_net2.txt` (9891 lines,
  133 candidates).
- Confirmation reader `lab/kc/bounddelta_show.py` (both sides, real text).

Builds compared (all `iPhone17,5`):

| tag | version | path |
|---|---|---|
| `23E254` | 26.4.1 (**target**) | `lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5` |
| `23F77` | 26.5 | `lab/kc/26.5/23F77__iPhone17,5/…` |
| `23G71` | 26.6 | `lab/kc/26.6/23G71__iPhone17,5/…` |
| `23G83` | 26.6.1 | `lab/kc/26.6.1/23G83__iPhone17,5/kernelcache.release.v59` |
| `24A446` | 27.0.1 | `lab/kc/27.0.1/24A446__iPhone17,5/…` |
| `24B156` | 27.2.1 | `lab/kc/27.2.1/24B156__iPhone17,5/…` |

Counts: **133** functions with net inserts ≥ 2 in some build; **109** with
net ≥ 4.

---

## 3. The classifier, and the four noise classes it does not remove

`classify()` returns one of `TRAP` / `BOUND+MUL` / `BOUND` / `OVF` /
`CMP-ONLY` / `BRANCH-ONLY` / `OTHER` from the mnemonics in the inserted run.
It is a **coarse sieve**, and four of its verdicts fire on non-guards. Read the
instructions before promoting a row.

1. **Loop counters read as `BOUND`.** `subs xN,xN,#K; b.ne` matches
   `CMPOPS`∪`BRANCHES`. Example: `AppleH16ANEInterface 0x899d3d0`
   (`first=24A446`, verdict `BOUND`) is an **init constructor** — `str wzr /
   strb wzr / bl …` with a `subs x10,x10,#3; b.ne` clear loop and a
   `bl` to a helper. **Not a guard.**
2. **PAC-return epilogues read as `TRAP`.** `brk #0xc471` is the ARM64e
   authenticated-return failure trap (`autibsp; eor x17,x30,x30,lsl#1; tbz;
   brk #0xc471`), and `brk #0xc472` is the `ptrauth` pointer-type check. Both
   are **toolchain hardening**, not hand-added guards. Example:
   `AppleStockholmControl 0x931bd84` (`TRAP`) and `IONVMeFamily 0x9d6d2d8`
   (`TRAP`) are epilogue-only.
3. **Arithmetic/flag selects read as `BOUND`/`OVF`.** `tst w8,#1; csel …` and
   a divide-by-constant (`umulh` + `lsr`) match the sieve. Examples:
   `AppleProxDriver 0x90de760` (a `cmp x8,#0x3b9aca00` 1-second interval test
   plus `umulh/lsr #0x12`), `IONVMeFamily 0x9d6d4cc` (a flag-driven value
   select), `AppleEmbeddedTempSensor 0x89070b0` (a table scan). **Not guards.**
4. **The 27.0.1 global recompile.** Between `23G83` (26.6.1) and `24A446`
   (27.0.1) the whole kernelcache was rebuilt: kept counts jump from
   single/double digits to the **hundreds/thousands for every kext**
   (e.g. `AGXG17P` 17 → 1562, `M2ScalerCSCDriver` 238 → 7012,
   `H16ANEInterface` 294 → 4483). A `first=24A446` attribution is therefore
   **recompile churn unless the inserted run is a clean, self-contained
   guard**. The reliable targeted-fix signal lives in the 26.5 / 26.6 / 26.6.1
   wave, where kept counts stay small.

After these four filters only **seven** kexts retain a defensibly real guard
(§5–§7).

---

## 4. Per-kext delta table

net ≥ 4 candidates per kext; `first` = earliest build with a real insert.

| kext | t8140 openable | n | first-fix spread | real guard? |
|---|---|---|---|---|
| `com.apple.driver.AppleM2ScalerCSCDriver` | `[0-7]` | 19 | 2×`23F77`, 1×`23G71`, 16×`24A446` | **yes** (0x8db04f8 targeted) |
| `com.apple.driver.AppleJPEGDriver` | `[0-7]` | 13 | 10×`23G71`, 3×`24A446` | **yes** (0x8d33fe4, 0x8d3671c) |
| `com.apple.AGXG17P` | `[1]` | 12 | 2×`23F77`, 2×`23G71`, 7×`24A446`, 1×`24B156` | **yes** (0x82aa038, 0x82ae9a4, 0x82aeb38) |
| `com.apple.driver.AppleH16ANEInterface` | `[1,4]`,`[1]` | 24 | 1×`23G71`, 4×`24A446`, 19×`24B156` | **yes** (0x89a714c @26.6) |
| `com.apple.driver.AppleM68Buttons` | `[2]` | 3 | 2×`23G83`, 1×`24A446` | **yes** (0x8e7754c, 0x8e77810 @26.6.1) |
| `com.apple.iokit.IOSurface` | `[0]` | 5 | 1×`23G71`, 4×`24A446` | **partial** (0x9edeba4 unlink; rest lifecycle) |
| `com.apple.iokit.IOHIDFamily` | `[2]` | 5 | 4×`23F77`, 1×`23G71` | **partial** (0x9ce799c ptrauth) |
| `com.apple.driver.AppleProxDriver` | `[2]` | 6 | 5×`23F77`, 1×`24A446` | no (arithmetic/interval) |
| `com.apple.driver.AppleSEPKeyStore` | `[0-7]` | 6 | 5×`23G71`, 1×`24A446` | no (logging; handler never located) |
| `com.apple.driver.AppleMobileDispH17P-DCP` | `[0-7]` | 3 | 3×`24A446` | no (init/feature) |
| `com.apple.iokit.IOMobileGraphicsFamily-DCP` | `[0-7]` | 4 | 2×`23F77`, 2×`24A446` | no (init/feature) |
| `com.apple.driver.AppleSPU` | `[2]` (x2 classes) | 2 | 2×`24A446` | no (`OTHER`) |
| `com.apple.driver.AppleStockholmControl` | *(not t8140-openable)* | 2 | 2×`24A446` | no (PAC epilogue + vtable split) |
| `com.apple.driver.AppleARMPMU` | *(not t8140-openable)* | 2 | 2×`24A446` | no (`CMP-ONLY`) |
| `com.apple.driver.AppleEmbeddedTempSensor` | `[2]` (x2 classes) | 1 | 1×`24A446` | no (table scan) |
| `com.apple.iokit.IONVMeFamily` | `[2]` | 2 | 2×`24A446` | no (PAC epilogue + flag select) |
| `com.apple.driver.AppleTemperatureSensor` | *(not t8140-openable)* | 0 | — | — |

Kexts with **zero** net≥2 candidates in any build: `AppleHapticsSupportLEAP`
(`AHSTemperatureReporter`), `IOMobileGraphicsFamily` (non-DCP),
`IOBiometricFamily`, `AppleSmartIO2`, `AppleSMC`.

t8140-only kexts examined this pass:

- `com.apple.driver.AOPTouchKext` (`AOPTouchHIDDriver [2]`): **no** isolated
  guard on the 26.5/26.6 line (0/1/1 kept). From `24A446` the matcher reports
  57 "kept" with `ins 18→19`-class single-instruction churn and two brand-new
  `[ins]` functions — whole-kext realignment, not a guard.
- `com.apple.driver.AppleALSColorSensor` (`AppleSPUVD6287 [2]`): same pattern —
  3 trivial kept at 26.5/26.6, then 490 "kept" at `24A446` with a `-0x1` net
  `BOUND` (reordering). Whole-kext realignment; **no** targeted guard. (This
  matches `results/ave_avd_disp_deltas_2026-12-01.md`: the ALSColor handler is
  structurally identical 27.0.1→27.2.)

---

## 5. Evidence — the real guards (literal instructions)

### 5.1 `com.apple.AGXG17P` — the strongest single bound chain (`first=23F77`, 26.5)

`0xfffffff0082aa038`, `ins 926 → 978`, net +52. On `23E254` the code indexed a
table directly with `sxtw x25,w22` / `lsl x10,x25,#2` and no compares. From
26.5 it inserts, before the index use:

```
+ ldr  w25, [x8, #0x10]
+ cmp  w25, #3                    <- new bound on index
+ b.hs 0xfffffff0082aeebc         <- out-of-range -> assert
+ ldr  w23, [x23, #0xc]
+ tbnz w23, #0x1f, 0xfffffff0082aeee4   <- negative -> assert
+ cmp  w23, w0                    <- cross-check against count
+ b.hs 0xfffffff0082aef0c
+ umull x8, w25, w0               <- overflow-checked product
+ tst  x8, #-0x100000000
+ b.ne 0xfffffff0082aee38
+ adds w8, w23, w8
+ b.hs 0xfffffff0082aee38         <- add overflow
+ cmp  w8, #0xc0
+ b.hs 0xfffffff0082aee38         <- final range
```

The remainder of the insert run is the assert path (`adrp/add` file+line
strings, `bl 0xfffffff00aed6874`). Same guard present in `23F77`, `23G71`,
`23G83` — it dates to **26.5**, absent on `23E254`.

Two further **length bounds** on the same kext land at **26.6** (`23G71`):

```
0xfffffff0082ae9a4  ins 101->113, +12:  + cmp w1, #0x400 ; b.hs <assert>
0xfffffff0082aeb38  ins  56->68,  +12:  + cmp w1, #0x3ff ; b.hi <assert> ; + cbz w19
```

**Reach caveat (unchanged):** `root16e/leads.md` row 2 — `0xfffffff0082aa038`
is slot 17 of a 47-slot vtable at `0xfffffff007d50f30`, installed by the
constructor at `0xfffffff00830f130`; direct-call reachability = 0. The class
`AGXAcceleratorG17P [1]` **is** app-openable; the guarded *function* is not yet
proven reachable from an app call.

### 5.2 `com.apple.driver.AppleM2ScalerCSCDriver` — targeted input-field bound (`first=23F77`, 26.5)

`0xfffffff008db04f8`, `ins 26 → 39`, net +13, external-method selector body
(recovered legacy table `0x7e42e70`, stride 0x30, 12 selectors):

```
O  cmp x2, #0x18 ; b.ne <bad>          (pre-existing struct-size gate)
N  mov x20, x1
N  ldr w8, [x1]                        <- field read from the caller struct
N+ cmp w8, #4                          <- NEW bound
N+ b.lo 0xfffffff008db489c             <- out-of-range -> error
N  mov w19, #0x2c2 ; movk w19, #0xe000 ; lsl #16   -> 0xe00002c2 (kIOReturnBadArgument)
```

This is a **hand-placed validation of an external-method input field** with a
concrete error return — the cleanest targeted fix in the sweep. Second site
`0xfffffff008de1560` (`ins 317 → 337`, +20) adds the compiler index-hardening
idiom inside an existing table walk (`lsl #3; cmp …,sxtw; csel`).

No `brk`; two new `bl`s (a check and a release) are the error path.

### 5.3 `com.apple.driver.AppleJPEGDriver` — bounds-safety instrumentation (`first=23G71`, 26.6)

`0xfffffff008d33fe4`, `ins 331 → 419`, net +88, in the JPEG parser. From 26.6
the flexible-array index use carries the compiler-emitted hardening idiom:

```
+ subs x9, x9, x8 ; b.lo <trap>        <- pointer-order
+ lsr  x10, x9, #0x20 ; cbnz x10, <trap>  <- size fits 32-bit
+ cmp  x10, w24, uxtw ; b.ne <trap>    <- sign-extend round-trip
+ tbnz w24, #0x1f, <trap>              <- negative index
+ cmp  w24, w9 ; b.hs <trap>           <- index < size
+ adds x8, x8, w24, uxtw ; cset w10, hs ; sbfx ; eor ; cbnz <trap>  <- add overflow
```

Plus a direct value bound in `0xfffffff008d3671c` (`TRAP`, `ins 330 → 395`):

```
+ cmp w26, #1, lsl #12   ; b.ls <ok>   <- w26 must be <= 0x1000
+ cmp w26, #0xf7f        ; b.ls <ok>
```

and the same idiom in `0xfffffff008d37670`. Reach is the best of the set
(`AppleJPEGDriver [0-7]`, recovered 2022 dispatch table `0x7e2f7f8`, 10
selectors, with `0x1000`/`0xda0` bitstream inputs). This is a **broad
hardening recompile of the parser**, not one enumerated CVE fix, but the
result on the target is the same: the bound is absent on `23E254`.

### 5.4 `com.apple.driver.AppleH16ANEInterface` — table-index bound (`first=23G71`, 26.6)

`0xfffffff0089a714c`, `ins 241 → 260`, net +19 (H11ANEIn / H1xANELoadBalancer
kext):

```
+ ldr w12, [x23]
+ cmp w12, #3                <- NEW bound on a 4-entry table index
+ b.hi 0xfffffff0089b3c90
+ lsl x11, x12, #3
+ cmp x11, w11, sxtw ; csel x12, x12, <guard>, eq   <- bounds-safety select
```

The 27.x ANE rows (`0x899d3d0` +47, `0x899e578` +272, the `24B156` traps
`0x899d404`/`0x899d438`/…, and `0x899e614`) are the same `cmp #3` /
`cmp w8,#0x3b` / `cmp w19,#0xe000…` idioms at larger scale — **27.0.1/27.2.1
recompile** plus real range checks in an error-classification function. Their
individual "first fix" is not isolable from the global recompile.

### 5.5 `com.apple.driver.AppleM68Buttons` — length bounds + panic assert (`first=23G83`, 26.6.1)

```
0xfffffff008e7754c  ins 88->123, +35:
  + sub x9, x23, x10 ; cmp x9, #3 ; b.ls <ok>
  + ldr w10, [x8], #4 ; sub x9, x9, #4 ; cmp x9, x10 ; b.lo <error>
  + ... panic record w8=#0xbc3 ... ; + mov w21, #-0x10

0xfffffff008e77810  ins 52->72, +20:
  + ldr w8, [x0] ; cbz w8, <ok>
  + sub x9, x1, #4 ; cmp x9, x8 ; b.lo <error>
  + ... panic record w8=#0xc14 ...
```

Clean caller-length bounds with a trip to a panic/assert record. `[2]` only,
and `openable_uc_audit` recovered **no** dispatch table for `AppleM68Buttons`
(handler reached by an override switch).

### 5.6 `com.apple.iokit.IOSurface` — integrity + lifecycle, not a size bound (`first=23G71`/`24A446`)

- `0xfffffff009edeba4` (`first=24A446`, +17): doubly-linked-list unlink
  integrity checks —
  `ldr x9,[x23,#0x30]; cmp x9,x8; b.ne <abort>` /
  `ldr x9,[x8]; cmp x9,x20; b.ne <abort>` — the classic "entry->prev == &entry"
  safe-unlink guard.
- `0xfffffff009ede810` (`first=24A446`, +170) is **not** a size bound: the
  `BOUND` verdict comes from `cmp xN,#0; cset/csel`, and the body is the
  client **NotReady lifecycle** rewrite (`CVE-2026-112477`, D1 in
  `results/unattributed_fixes_hunt_2026-11-25.md`).
- `0xfffffff009f08810` (`first=23G71`, `BRANCH-ONLY`, +24) is a guard-branch,
  no compare.

### 5.7 `com.apple.iokit.IOHIDFamily` — vtable `ptrauth` check (`first=23F77`, 26.5)

`0xfffffff009ce799c` (`TRAP`, `ins 120 → 146`):

```
+ ldr x16, [x0] ; … ; ldr x8, [x16, #0x20]!
+ blraa x8, x16
+ mov x17, x0 ; ldr x16, [x0] ; xpacd x17 ; cmp x16, x17
+ b.eq <ok>
+ brk #0xc472                      <- pointer-auth TYPE-check trap
```

This is compiler hardening of the virtual dispatch (`ptrauth` type
discrimination), real but not a length/index bound. `0xfffffff009c9d5cc`
(`BOUND`, +26) is register churn around a pre-existing `cmp w22,#2; b.hi`.

---

## 6. First-fix build mapping (compressed)

| build | what first appears | confidence |
|---|---|---|
| `23F77` / 26.5 | AGX `0x82aa038` index chain, `0x82b9100`; M2Scaler `0x8db04f8`, `0x8de1560`; IOHID `0x9ce799c` ptrauth; IOMobileGFX-DCP `0x9d2b498` (init) | **high** (small kept counts) |
| `23G71` / 26.6 | AGX `0x82ae9a4`, `0x82aeb38`; ANE `0x89a714c`; JPEG parser set; IOSurface `0x9f08810` | **high** for AGX/JPEG (kept 17 / 27) |
| `23G83` / 26.6.1 | M68Buttons `0x8e7754c`, `0x8e77810` | **high** |
| `24A446` / 27.0.1 | the bulk of M2Scaler (16), AGX (7), ANE (4), IOSurface (4), IONVMe, Prox, SEPKeyStore, MobileDisp | **low** — global recompile |
| `24B156` / 27.2.1 | ANE 19, AGX 1 | **low** — global recompile |

---

## 7. Ranking rubric

`score = reach × guard`, each 0–10.

- **reach** = openable type count (0–8) × whether a dispatch table was
  recovered × whether the guarded function is proven reachable.
- **guard** = strength of the new code: `10` = index+mul+overflow+range chain
  on a caller value; `8–9` = constant/index bound with an error or assert
  on a caller length/index; `6–7` = bounds-safety instrumentation or
  `ptrauth` dispatch check; `≤4` = lifecycle/integrity or non-guard.

| kext | reach | guard | score | note |
|---|---|---|---|---|
| M2ScalerCSCDriver | 9 | 9 | **81** | 8 types + 12-sel table; targeted field bound |
| AppleJPEGDriver | 10 | 7 | **70** | 8 types + 10-sel table; broad instrumentation |
| AGXG17P | 5 | 10 | **50** | 1 type; function reach unproven; best single guard |
| AppleH16ANEInterface | 6 | 6 | 36 | 2 classes, 4 tables; recompile-heavy |
| IOSurface | 7 | 4 | 28 | 60 selectors; lifecycle + unlink, not a size bound |
| AppleMobileDispH17P-DCP | 9 | 3 | 27 | 8 types; deltas are init/feature |
| AppleM68Buttons | 3 | 8 | 24 | 1 type, no table; clean length bounds |
| IOHIDFamily | 4 | 6 | 24 | 1 type; ptrauth dispatch check |
| SEPKeyStore | 9 | 2 | 18 | 8 types; handler never located; logging-only deltas |
| AppleProxDriver | 4 | 2 | 8 | arithmetic/interval only |

---

## 8. Top-3 shortlist

### #1 `com.apple.driver.AppleM2ScalerCSCDriver` — score 81
App-openable `[0-7]` (8 types) with a recovered legacy `IOExternalMethod` table
(`0x7e42e70`, 12 selectors). Between `23E254` and `26.5` the external-method
handler `0xfffffff008db04f8` gains a **targeted bound on a caller-supplied
input field** (`ldr w8,[x1]; cmp w8,#4; b.lo`) returning
`0xe00002c2` — the only clean hand-placed validation-with-error-code found. A
second handler (`0x8de1560`) gains index hardening in the same window. Highest
reach × targeted guard. Next check: bind `0x8db04f8` to its selector and the
`w1` field offset in the app-supplied struct.

### #2 `com.apple.driver.AppleJPEGDriver` — score 70
App-openable `[0-7]` (8 types) with a recovered `IOExternalMethodDispatch2022`
table (`0x7e2f7f8`, 10 selectors, `0x1000`/`0xda0` bitstream inputs). At `26.6`
the parser (`0x8d33fe4`, `0x8d3671c`, `0x8d37670`) gains the full bounds-safety
index/length guard set. Broad rather than enumerated, but the guard is real and
absent on the target, and the reach is the widest in the set. Next check: map
which of the 10 selectors reach `0x8d33fe4` and whether the guarded index is
caller-influenced in the JPEG frame.

### #3 `com.apple.AGXG17P` — score 50
App-openable `[1]` (one type). Carries the **strongest single guard** in the
sweep: `0x82aa038` gains a full index (`cmp w25,#3`) → cross-check
(`cmp w23,w0`) → `umull`+overflow-test → `adds`+carry → final-range
(`cmp #0xc0`) chain at `26.5`, plus two length bounds (`cmp w1,#0x400`,
`cmp w1,#0x3ff`) at `26.6`. Reach is limited: the guarded function is slot 17
of a 47-slot vtable with no direct caller found (`root16e/leads.md`), so class
openability is proven but function reachability is not. Ranked third on the
reach × guard product despite the best guard quality. Next check: identify the
vtable owner's caller so the reach score can rise.

**Runners-up.** `AppleH16ANEInterface` (score 36; clean `cmp w12,#3`
table-index bound at 26.6 but recompile-heavy) and `AppleM68Buttons`
(score 24; two clean length bounds + panic assert at 26.6.1, but `[2]`-only and
no table). `IOSurface` is a top reach surface whose delta is lifecycle/unlink,
not a size bound, so it does not fit the "bound delta" objective.

---

## 9. Limits and standing verdict

- The sweep is a **localization**, not a proof of exploitability. No primitive
  is demonstrated, and the AGX guard's function reachability is unproven.
- Diff normalisation (masked constants) hides a *changed* bound; it detects
  only added/removed instructions. A clamp tightened in place would not appear.
- The `24A446`/`24B156` rows are contaminated by the 27.0.1 global recompile;
  only their self-contained guards (e.g. IOSurface unlink integrity) survive
  that filter.
- `AppleKeyStore`'s handler was never located statically
  (`results/openable_uc_audit_2026-11-25.md`), so its 8-type surface cannot be
  graded by this method.
- The two t8140-only kexts (`AOPTouchKext`, `AppleALSColorSensor`) show
  whole-kext realignment at 27.x and no isolated guard; they are closed for
  this sweep.

Standing verdict unchanged: **`kread backend: NONE`, `kwrite backend: NONE`**,
`target proof: CLOSED`, `lead 9` consumed. No device operation was performed.

