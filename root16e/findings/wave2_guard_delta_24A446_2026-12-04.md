<!--
[INPUT]: the 24A446 and 24B156 iPhone17,5 kernelcaches under lab/kc, the
         body-hash alignment engine lab/kc/kext_semdiff.py, and the wave-2
         impact list of app-openable kexts.
[OUTPUT]: the per-kext changed-function census 24A446->24B156, the verified
          category-(a) set of guards Apple added *after* the device build, and a
          ranked wave-3 shortlist.
[POS]: wave-2 host-only static pass. Supplements findings/rebase_24A446_2026-12-04.md
       (which named the live leads); this file localizes the new bounds. Feeds
       leads.md row 20 (HID/SPU caps-table OOB read).
-->

# Wave 2 — guard delta `24A446` → `24B156` (app-openable kexts)

Host-only, static. Target build = iOS 27.0.1 / `24A446` (`iPhone17,5`, t8140,
arm64e). Fix oracle = iOS 27.2.1 / `24B156`. No device command was issued; the
device was not touched.

The question this pass answers: **which bounds did Apple add to app-openable
kexts strictly after `24A446`?** A bound is "added after the device build" when
the guarded operation is unguarded on `24A446` and guarded on `24B156` (build
order `24A446 < 24B119 < 24B156 < 24C50*`).

## 1. Method

1. Align `24A446` vs `24B156` per kext by **loose body hash**
   (`kext_semdiff.align`): immediates and displacements are folded, so only a
   real instruction-*sequence* change survives; insertions/reorderings cannot
   corrupt the pairing.
2. For every sequence-changed pair, subtract the multiset of comparison-like
   instructions on the old side from the new side. A comparison that did **not**
   exist on `24A446` is a candidate bound.
3. Re-disassemble both bodies **without immediate folding** and read the diff by
   hand. This step is mandatory: folding makes register renames and reordered
   checks look like added comparisons (see §5). Only a raw diff separates a
   genuine new bound from churn.

Classification labels:

- **(a)** new comparison + conditional branch before a copy / index / store. In scope.
- **(b)** recompile churn: register renaming, struct-offset/`adrp` moves, a check
  that already existed but reordered or re-expressed.
- **(c)** unrelated (enum widening, logging/assert plumbing, CFG shaping).

## 2. Per-kext changed-function census (`24A446` → `24B156`)

Raw matrix: `results/rebase_24A446_kext_delta_2026-12-04.txt`.
Engine: `lab/kc/rebase_delta_sweep.py`.

| kext | funcs `24A446`→`24B156` | seq-changed | removed | added |
| --- | --- | --- | --- | --- |
| `com.apple.AGXG17P` | 3121→3142 | 72 | 1 | 22 |
| `com.apple.iokit.IOSurface` | 1330→1330 | 8 | 0 | 0 |
| `com.apple.iokit.IOGPUFamily` | 2002→2004 | 16 | 1 | 3 |
| `com.apple.driver.AppleJPEGDriver` | 1807→1807 | 3 | 0 | 0 |
| `com.apple.driver.AppleM2ScalerCSCDriver` | 10262→10276 | 90 | 11 | 25 |
| `com.apple.driver.AppleSEPKeyStore` | 1058→1060 | 23 | 14 | 16 |
| `com.apple.iokit.IOHIDFamily` | 2808→2809 | **57** | 1 | 2 |
| `com.apple.driver.AppleSPU` | 2330→2330 | 21 | 0 | 0 |
| `com.apple.driver.AppleM68Buttons` | 328→328 | 5 | 0 | 0 |
| `com.apple.driver.AppleProxDriver` | 196→196 | 0 | 0 | 0 |
| `com.apple.driver.AOPTouchKext` | 96→96 | 0 | 0 | 0 |

Total sequence-changed functions over the 11 in-scope kexts: **295**.

Comparison census (added-comparison presence, before raw verification — so it
over-counts): `IOHIDFamily` 37 funcs / 104 cmp+branch; `AGXG17P` 14 / 110;
`M2Scaler` 14 / 19; `IOGPUFamily` 3 / 4; `SEPKeyStore` 3 / 2; the rest 0.
Section 5 shows most of these collapse to churn under a raw diff.

## 3. Category-(a) shortlist — verified new bounds

Every entry below was confirmed by an immediate-preserving diff (§1 step 3). The
"guarded op" column names the exact access that was previously unbounded.

### A1 — `IOHIDFamily` caps-record readers (4 functions) — **the caps-table OOB read**

These are the four HID/caps record readers that gained a record-count bound
(and, in the last pair, a base null check) between `24A446` and `24B156`.

| `24A446` VA | `24B156` VA | branch added | guarded op on `24B156` |
| --- | --- | --- | --- |
| `0xfffffff00a0e4eec` | `0xfffffff00a127a5c` | `b.ge` | `ldr w8, [x9 + idx*0x14]` then `stp w8, w9, [x19]` |
| `0xfffffff00a0e5150` | `0xfffffff00a127cd8` | `b.ge` | `ldr w8, [x9 + idx*0x14]` then `stp w8, w9, [x19]` |
| `0xfffffff00a0ea228` | `0xfffffff00a12cdc8` | `b.ge` | `ldr w15, [x16 + idx*0x14]` then `stp w15, w16, [x13]` |
| `0xfffffff00a0ea314` | `0xfffffff00a12cecc` | `b.ge` | `ldr w15, [x16 + idx*0x14]` then `stp w15, w16, [x13]` |

Exact new instructions, `0xa0e4eec` → `0xa127a5c` (inserted before the element
read; the base load then moves to `x9`):

```text
N 20  str   w9,  [x19, #4]
N 21  ldr   w9,  [x20, #0x40]     ; count            <-- new
N 22  cmp   w8,  w9               ; idx ? count       <-- new bound
N 23  b.ge  <0xa127af0>           ; out-of-range exit <-- new
N 24  ldr   x9,  [x20, #0x38]     ; records base
...
N 33  ldr   w8,  [x10]            ; records[idx] read (previously unbounded)
      stp   w8,  w9,  [x19]       ; copy-out to caller structure
```

`0xa0ea228` → `0xa12cdc8` additionally null-checks the base:

```text
N 37  ldrsw x15, [x14, #8]        ; signed record index
N 38  cmp   w15, w11              ; idx ? count ([x2,#0x40])   <-- new bound
N 39  b.ge  <0xa12ce94>           ;                            <-- new
N 40  ldr   x16, [x2, #0x38]      ; records base
N 41  cbz   x16, <0xa12ce94>      ; base null check            <-- new
N 42  smull x15, w15, x12         ; idx * 0x14
...
N 49  ldr   w15, [x17]            ; records[idx] read
N 53  stp   w15, w16, [x13]       ; copy-out
```

**Index / length provenance (measured):**

- Index: a signed record index read from a per-element descriptor field
  (`[x14+8]` in `0xa0ea228`; `ldp w9,w8,[x8,#0x2c]` from `x8=[x20+8]` in
  `0xa0e4eec`). Stride is `0x14`; the read is `base + idx*0x14 (+8)`.
- Count: the sibling field at object `+0x40` (`[x20,#0x40]` / `[x2,#0x40]`).
  On `24A446` this field is not consulted before the read; `24B156` compares the
  index against it.
- Base: object `+0x38`.
- Caller provenance (uid-501 reachability) is **not** proven here — UNVERIFIED.

**Is this the lead row 20 caps-table OOB read?** Yes. The row-20 readers on
`23E254` (`0xfffffff009ca0004`, `0xfffffff009ca0258`) map to `24A446`
`0xa0e4eec` / `0xa0e5150` exactly:

```text
$ O=lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5
$ N=lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5
$ venv/bin/python lab/kc/kext_semdiff.py "$O" "$N" com.apple.iokit.IOHIDFamily \
      --address 0xfffffff009ca0004 --address 0xfffffff009ca0258
  0xfffffff009ca0004 -> 0xfffffff00a0e4eec
  0xfffffff009ca0258 -> 0xfffffff00a0e5150
```

So the `24B156` delta supplies **the missing count bound for the row-20
caps-table OOB read**, and it does so on four readers, not two. This is a
category-(a) confirmation of the row-20 live lead, not a new lead.

### A2 — `IOHIDFamily` `0xa1385a0` → `0xa17b1d4` (loop bound hoist)

`24A446` `0xfffffff00a1385a0` → `24B156` `0xfffffff00a17b1d4`. Branch added:
`b.hs`. Guarded op: an indexed iteration over an object list, with the loop
limit taken from a virtual call return value.

```text
24B156:
  ... blraa x8, x16          ; vcall returns the element count in w0
N 29  cmp   w21, w0          ; loop index ? vcall-returned count   <-- new
N 30  b.hs  <0xa17b364>      ;                                      <-- new
  ...
N 45  ldr x16, [x0]          ; extra tagged vcall added on the loop body
```

On `24A446` the bound existed only at loop *tail*; `24B156` hoists an
out-of-range test to loop head against a freshly fetched count and adds a
tag/authenticate virtual call per iteration. This is a genuine new bound, but it
is entangled with a loop re-architecture, so it ranks below A1.

### A3 — `AGXG17P` `0x851157c` → `0x851e9dc` (indexed state-table load)

`24A446` `0xfffffff00851157c` → `24B156` `0xfffffff00851e9dc`. Branch added:
`b.hi`. Guarded op: `ldr x2, [x21, x23, lsl #3]`.

```text
24B156:
N4710 cmp  x23, #0x24          ; loop index ? 36      <-- new
N4711 b.hi <0x85233a4>         ;                       <-- new
N4712 ldr  x2, [x21, x23, lsl #3]   ; table[x23] read
N4713 cmp  x23, #0x1d
N4714 b.eq <0x8523390>
N4715 cmp  x2,  #0x21
N4716 b.eq <0x85233a4>
  ...
N4722 add  x23, x23, #1
N4723 cmp  x23, #0x28          ; old loop limit was 0x25 -> now 0x28
N4724 b.ne <loop>
```

Category (a) mechanically, but the index is an internal loop counter and the
table is a fixed GPU state table (`adrp/add 0x7127000+0x370`), i.e. it bounds a
programming-sequence array, not an app-supplied index. Reachability of an
app-controlled value into `x23` is UNVERIFIED and unlikely.

## 4. Ranked wave-3 shortlist

1. **`IOHIDFamily` caps-record readers** — `0xa0e4eec` / `0xa0e5150` /
   `0xa0ea228` / `0xa0ea314` (→ `0xa127a5c` / `0xa127cd8` / `0xa12cdc8` /
   `0xa12cecc`). **Top pick.** Four functions, one shape: the record index is
   read from a descriptor field and used at `base + idx*0x14` with only a
   sibling count check added at `24B156`. This is the row-20 caps-table OOB
   read; the wave-3 deep pass should (i) prove a report-descriptor/caps-table
   delivery path from uid 501 to these readers, and (ii) confirm whether the
   `0xa0ea2xx` pair is a second reachable reader set not enumerated in row 20.
2. **`IOHIDFamily` `0xa1385a0` → `0xa17b1d4`** — runner-up; same app-reachable
   HID family, loop bound driven by a virtual-call count. Wave 3 should resolve
   the vcall at the loop head (`blraa`/`+0x28` slot) and confirm the index is
   not clamped upstream.
3. `AGXG17P` `0x851157c` → `0x851e9dc` — retained only as a table-load bound;
   index provenance is a fixed loop counter, so no app-input claim.

## 5. Churn exemplars (why the raw pass is mandatory)

- **`M2Scaler` `0x9113e00` → `0x914f4fc`.** The added-comparison census flags
  three `cmp idx,count` + `b.lo`/`b.hs` before indexed loads. Raw diff shows the
  identical three checks already exist in `24A446`; only register names
  (`x24↔x25`, `w21↔w24`) and the `adrp` bases moved. **Category (b).**
- **`SEPKeyStore` `0x95d5a50` → `0x9614698`.** Inserted `cmp w8,#2; b.eq` before
  the existing `cmp w8,#1; b.eq`. This widens an accepted enum value, not a
  memory bound. **Category (c).**
- **`M2Scaler` `0x912ad0c` → `0x9166368`.** Old `and w4,w23,#0x1ffffff` is
  replaced by `udiv x8,x24,x23; mov w25,#0x1ffffff; cmp w8,w25; csel w23,w8,w25,lo`
  then `mov x4,x23`. Same 25-bit clamp, re-expressed. **Category (b)/(c).**
- **`AppleM2ScalerCSCDriver` `0x9184b10` → `0x91c01e4`** carries a real `cmp
  x25,#6; b.hi` but guards a *shift* (`lsl x9, x27, x25`), not a memory access;
  it is a scratch value, **category (c)** for this pass.
- **`IOHIDFamily` `0xa0ea228`/`0xa0ea314`** are visible only inside a `replace`
  hunk, not an `insert`; an insert-only filter would have missed them. All four
  A1 readers must be read from the full raw diff.

## 6. Known-live lead confirmation (out of scope)

`com.apple.driver.AppleH16ANEInterface` appears in the same matrix with the
largest delta (`funcs 4959→5100`, `seq-changed 167`, `removed 2300`,
`added 2441`), consistent with the `CVE-2026-84595` rework
(`rebase_24A446_2026-12-04.md` §6). It is owned by a separate workstream; this
pass cites it only and does not re-derive it.

## 7. Raw semdiff commands (reproduce each shortlisted site)

```sh
O=lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5
N=lab/kc/27.2.1/24B156__iPhone17,5/kernelcache.release.iPhone17,5

# A1 — caps-record readers
venv/bin/python lab/kc/kext_semdiff.py "$O" "$N" com.apple.iokit.IOHIDFamily \
  --address 0xfffffff00a0e4eec --address 0xfffffff00a0e5150 \
  --address 0xfffffff00a0ea228 --address 0xfffffff00a0ea314

# A2 — loop bound hoist
venv/bin/python lab/kc/kext_semdiff.py "$O" "$N" com.apple.iokit.IOHIDFamily \
  --address 0xfffffff00a1385a0

# A3 — GPU state-table load
venv/bin/python lab/kc/kext_semdiff.py "$O" "$N" com.apple.AGXG17P \
  --address 0xfffffff00851157c
```

The shipped engine folds immediates to `#N`; the exact field offsets
(`#0x40` count, `#0x38` base, stride `0x14`) in §3 were read from a
capstone disassembly of the same bodies with immediates preserved.

## 8. Limits

- All addresses are host-only, measured in the named `iPhone17,5` kernelcache.
  No address was observed on the device.
- Category (a) here means "a bounds check Apple added after `24A446`"; it does
  **not** establish that the index or length is app-controlled. Provenance for
  A1 is a descriptor field — upstream app reachability remains UNVERIFIED.
- The census over-counts before raw verification; §3 and §5 are the verified
  set. Remaining `IOHIDFamily`/`AGXG17P` candidates with an added comparison but
  no verified app-input index were left unclassified.

No new live lead was found beyond the row-20 surface, so `leads.md` was not
modified.

RUNG: `rung-3` (wave-2 static; no device run)
FILE: root16e/findings/wave2_guard_delta_24A446_2026-12-04.md

