# AVE/AVD decode-lead localization + AGX/CLCD dispatch deltas — 2026-12-01

Device: iPhone 16e (`iPhone17,5`, `t8140`), iOS `26.4.1` / `23E254`. Target build
unchanged; no flash, no restore, no reboot. All work is static, over the captured
kernelcaches under `lab/kc/`.


## 1. Method

`kext_semdiff.py` (body-hash alignment, loose normalisation) runs directly on the
plain Mach-O kernelcaches now in `lab/kc/` — no decompression step is needed, and
a full kext pair diffs in about one second. String/ownership census uses
`uc_paths.kext_regions` to attribute every hit to its owning kext and section.

Builds compared (all `iPhone17,5`):

| tag | version | path |
| --- | --- | --- |
| `23E254` | 26.4.1 | `lab/kc/23E254/.../kernelcache.release.iPhone17,5` |
| `23F77` | 26.5   | `lab/kc/26.5/...` |
| `23G71` | 26.6   | `lab/kc/26.6/...` |
| `23G83` | 26.6.1 | `lab/kc/26.6.1/.../kernelcache.release.v59` |
| `24A446`| 27.0.1 | `lab/kc/27.0.1/...` |
| `24B156`| 27.2.1 | `lab/kc/27.2.1/...` |

## 2. 112689 fix window, measured

The HEVC long-term-reference bound strings do not exist in any build up to and
including `24A446`; they appear only in `24B156`:

```
23E254: num_long_term_ref_pics_sps count=0
23F77:  num_long_term_ref_pics_sps count=0
23G71:  num_long_term_ref_pics_sps count=0
23G83:  num_long_term_ref_pics_sps count=0
24A446: num_long_term_ref_pics_sps count=0
24B156: num_long_term_ref_pics_sps count=1
```

The added asserts in `com.apple.driver.AppleAVE2` (24A446 -> 24B156), verbatim
from the shipped diff text:

```
+ "2 <= pInfo->VideoParamsDriver.userDPBnumFrames && pInfo->VideoParamsDriver.userDPBnumFrames <= (((16) > (15) ? (16) : (15)) + 1)"
+ "num_ref_frame <= ((16) > (15) ? (16) : (15))"
+ "pInfo->sHEVC_RPS.strps.num_short_term_ref_pic_sets < 65 && (pInfo->sHEVC_RPS.slice_ltrps.num_long_term_sps + pInfo->sHEVC_RPS.slice_ltrps.num_long_term_pics) <= 16"
+ "pInfo->saHEVC_SPS[i].sps_max_sub_layers_minus1 < 7 && pInfo->saHEVC_SPS[i].num_long_term_ref_pics_sps <= 16"
```

So the fix is a set of HEVC SPS / RPS long-term-reference bounds checks that landed
in **27.2 (`24B156`)** — matching Apple's 27.2 advisory line for CVE-2026-112689
(`AVEVideoEncoder`). The PoC README's "fixed in 26.4" table is wrong: `23G71`/`23G83`
still lack the check.

## 3. Owner correction: the string is in AppleAVD; the assert text is in AppleAVE2

Attributing the literal strings to a kext by section:

```
24B156  num_long_term_ref_pics_sps -> com.apple.driver.AppleAVD  __os_log   0xfffffff007300c2b
24B156  num_long_term_pics         -> com.apple.driver.AppleAVD  __os_log   0xfffffff007300e49
24B156  sps_max_sub_layers_minus1  -> com.apple.driver.AppleAVD  __os_log   0xfffffff007300bf5
24A446  (all three)                -> absent
```

Two distinct facts, not a contradiction:

- The **decoder** `com.apple.driver.AppleAVD` gained an `__os_log` site naming the
  long-term fields in 27.2 (the string is a log format, so it has no `adrp+add`
  xref — the reference goes through the `__os_log` descriptor, which is why a
  direct string-xref scan returns nothing).
- The **encoder** `com.apple.driver.AppleAVE2` carries the source-expression asserts
  in §2. Apple's CVE component name (`AVEVideoEncoder`) matches the encoder.

Reachability split:

- `AppleAVE2UserClient` is **not** app-openable: `0xe00002e2`
  (`kIOReturnNotPermitted`) for types 0-5, `0xe00002bd` (`kIOReturnNoMemory`)
  for types 6-7. The app's only AVE2 route is VT *encode*, and the private context
  the suspected state needs is not populated by the public property path.
- `AppleAVD` is the **decode** kext. On-device `vtprobe 1` already proved the app
  can create a `VTDecompressionSession` and submit a crafted access unit
  (`VTDecompressionSessionDecodeFrame -> 0`), with decode running out-of-process
  but the kernel AVD kext parsing the bitstream. The 27.2 decoder-side change is
  therefore the app-reachable half.

`kext_semdiff` on the decoder for the nearest fix (24A446 -> 24B156) is small:
`funcs 2328 -> 2328, __text +0x8`, 23 paired functions; the only one with real
code growth is `0xfffffff0086ac850 -> 0xfffffff0086d6df0` (272 -> 294, +22), which
adds a modulo-7 index computation and bounds compares around a table access
(`umull/lsr/add/sub/ubfiz` then `cmp ... ; csel`), consistent with a newly
range-checked reference-array index.

## 4. AGXAcceleratorG17P — an app-openable surface with a 26.5 bound delta

`com.apple.AGXG17P` is on the 23E254 app-openable list (`svcscan`: 18 openable
services include `AGXAcceleratorG17P [1]`). Between 23E254 and every later build
its function `0xfffffff0082aa038` grows `926 -> 978 (+52)` with a newly inserted
guard — present identically in `23F77`, `23G71`, `23G83` (so it dates to **26.5**,
absent on the 26.4.1 target):

```
N   682 ldr  w25, [x8, #N]
N   683 cmp  w25, #3          <- new bound
N   684 b.hs #N
...
N   696 cmp  w23, w0          <- new cross-check
N   697 b.hs #N
N   698 umull x8, w25, w0     <- new overflow-checked product
N   699 tst  x8, #N
N   700 b.ne #N
N   701 adds w8, w23, w8
N   702 b.hs #N
N   703 cmp  w8, #N
N   704 b.hs #N
```

In 23E254 the old code indexed a table directly with `sxtw x25, w22` and
`lsl x10, x25, #2` and had none of these compares. This is a bound/overflow guard
on a computed index.

**Reachability is not proven.** A static reference scan on the 23E254 image found
no direct `bl`/`b` caller, no `adrp+add` materialisation, and no signed or plain
pointer slot (8-byte aligned, low-word match) to `0xfffffff0082aa038`. The function
is reached indirectly (command-table / vtable dispatch or a jump table). Treating
this as an exploit candidate requires resolving that dispatch first.

## 5. AppleCLCD2 / IOMobileGraphicsFamily — benign

`com.apple.driver.AppleMobileDispH17P-DCP` (owner of class `AppleCLCD2`) and
`com.apple.iokit.IOMobileGraphicsFamily` (+ the `-DCP` variant) show no bound or
trap delta:

- CLCD (`23E254` vs `23F77/23G71/23G83`): 2-3 changed functions, 1 added 0xc
  function; deltas are `ldr dN,[xN]` -> `ldr dN,[xN,#off]` relocations and one
  `adrp+add` immediate change. Zero new `brk`.
- IOMobileGraphicsFamily `-DCP`: one function `521 -> 567 (+46)` that performs two
  property reads (lengths 7 and 4) and a value fetch — an initialisation feature,
  not a guard. Zero new `brk`.
- AGXG17P deltas contain only the pre-existing `brk` traps; §4's guard is the only
  security-shaped change.

## 6. Standing verdict

`kread backend: NONE`, `kwrite backend: NONE` — unchanged. This receipt adds:
localization of the 112689 fix to 27.2 and to the AVE2 asserts / AVD decoder, and
one new app-openable surface (`AGXAcceleratorG17P`) whose missing-on-target guard
is real but whose reachability is unproven. No read or write primitive was
demonstrated, and no device memory was touched.

