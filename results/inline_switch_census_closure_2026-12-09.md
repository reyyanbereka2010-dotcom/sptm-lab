/**
 * [INPUT]: raw fileset `lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.
 *          iPhone17,5` (78 036 992 B, arm64e); the `kcinline_tables.py` census
 *          `/tmp/kcinline_24A446.json` (527 inline jump tables, 17 783 slots,
 *          83 kexts, generated from *this same* file); `lab/kc/va_disasm.py:
 *          segments`; capstone arm64; the app-openable open census
 *          `results/app_surface_16e_2026-12-09/` (fuzzcov_*.txt, probe_types.txt)
 *          and `results/app_openable_bound_delta_sweep_2026-12-01.md`.
 * [OUTPUT]: the closure verdict for the "classification of the 527 inline
 *           switches" open item — the census is dominated by internal/leaf
 *           switches, not `externalMethod` overrides; a reproducible two-stage
 *           discriminator; the enumerated genuine app-openable dispatchers; and
 *           the one new unreferenced large-ARGS-index shape found (AGX fn
 *           `0x849cb34`), with its reachability status.
 * [POS]: retires the last item named "open" by the 2026-12-09 STATUS entry. It
 *        does not introduce a kernel R/W primitive; it removes a false lead
 *        family and pins which dispatchers the data-table audit (leads row 19)
 *        could not see. Raw-file VAs only — NOT interchangeable with the
 *        flattened `kernel-24A446.decompressed` addresses quoted in older docs
 *        (different layout; e.g. AKS externalMethod is `0x95c44dc` raw vs
 *        `0x916c778` decompressed).
 */

# Inline-switch census — closure verdict (`24A446`, raw fileset)

Build: iOS 27.0.1 `24A446`, iPhone 16e `iPhone17,5`, t8140, arm64e.
All addresses are static VAs in the **raw` fileset** named above (KASLR-slide
relative at runtime). Method: host-only capstone disassembly; no device contact.
Every claim below is **[O]bserved** in that file unless tagged `[I]`.

## 1. The open item and why it looked promising

`kcinline_tables.py` found **527 inline jump tables in 83 kexts** (17 783 slots)
that the `__DATA_CONST` `IOExternalMethodDispatch{2022}` scan (`kctriage.py`)
cannot see. Because `AppleKeyStore`, `AppleM2ScalerCSCDriver`, `AGXG17P`, and
the display stack own **no** data table, the working hypothesis was that their
`externalMethod` override *is* one of these inline switches — i.e. an
app-reachable selector dispatcher that the row-19 audit never enumerated.

## 2. Stage-1 heuristic is UNSOUND (counterexample, [O])

The first discriminator tested was "does the function move its own `w1` (the
`externalMethod` selector argument) into the switch-index register?". It flagged
**AGX `fn 0xfffffff00845d304`** (66 selectors) as `externalMethod`-class.

Disassembly of its 66 case blocks disproves that:

```text
fffffff00845d304  bti c
fffffff00845d308  mov w8, #0
fffffff00845d30c  strb wzr, [x2]          ; zero an OUT param
fffffff00845d310  cmp w1, #0x41
fffffff00845d314  b.hi #0xfffffff00845d344
fffffff00845d318  mov w16, w1
... adr/add/br jump table ...
fffffff00845d33c  bti j ; ldr w8,[x0,#0x48c] ; ret
fffffff00845d344  bti j ; mov w0,w8 ; ret              <- "default"
fffffff00845d350  bti j ; ldr w8,[x0,#0x46c] ; mov w0,w8 ; ret
fffffff00845d360  bti j ; ldr w8,[x0,#0x470] ; mov w0,w8 ; ret
... every case is  ldr w8,[x0,#0x458..0x48c] ; ret      (15 distinct leaves)
```

Its `w1` is an **enum argument of a field getter**, and the 66 "selectors" fold
onto 15 tiny leaf blocks that return `this+0x458 .. this+0x48c`. It is *not*
`externalMethod`: there is no `x2` args pointer, no `IOExternalMethodArguments`
layout, and no work. Conclusion: **moving `w1` into the index register is a
compiler idiom for any switch on the second argument, and does not identify
`externalMethod`.**

The same trap produced the other stage-1 "arg-derived" rows (IOMobileGraphics-
Family `n=322` are the status→string tables named in the 2026-12-09 entry; the
M2Scaler `n=66/70` rows are likewise small internal switches).

## 3. Stage-2 discriminator: function framing ([O])

A reliable split is by **ARM64e function framing** at the containing function
start (nearest preceding `pacibsp` or `bti c`):

| class | meaning | count |
| --- | --- | --- |
| framed (`pacibsp`, own frame) | a real method/worker body | **306** |
| leaf (`bti c`, no frame) | accessor / predicate / stub | **71** |
| (tables whose containing fn could not be resolved) | — | 150 |

Of the 306 framed switch functions, the genuine `externalMethod`-shaped ones
(framed **and** the prologue early-uses both `x1` and `x2`) number **261**, but
that is still an over-count because internal state machines also take `(x0,x1,
x2)`. The decisive attribution remains the **vtable/fixup** link, which is what
row 19 already used for `AppleKeyStore` (`0x95c44dc`, see §4).

## 4. Genuine app-openable inline dispatchers ([O])

Applying framing + a full prologue read to the app-openable kext owner set, the
inline switches that are real, framed, multi-block dispatchers are:

| kext | selectors | fn (raw VA) | note |
| --- | --- | --- | --- |
| `AppleSEPKeyStore` | **169** | `0xfffffff0095c44dc` | **`AppleKeyStoreUserClient::externalMethod`**: `mov x25,x1` (selector), `mov x19,x2` (args), `subs w28,w1,#1; b.eq`, bound `cmp w28,#0xa8`. Dumps to a 169×s32 table. Audited (row 19): 0 findings. |
| `AppleM2ScalerCSCDriver` | 122 | `0xfffffff0090db040` | real dispatcher on `w25`; `bti j` case entries do packed-field work. Swept 0..255 by `fuzzsvc`; no trip (row 9/10/11). |
| `AppleM2ScalerCSCDriver` | 70/70/66×4/15/12 | `0x90fd034` … | per-op helper switches; no args-length/index to memory. |
| `AppleH16ANEInterface` | 196/48/15 | `0x8cae568` … | ANE dispatchers; ANE also owns data tables (`kctriage` 7). Audited (leads live row). |
| `AGXG17P` | 18/17/15 | `0x84c222c` / `0x851715c` / `0x849cb34` | no reachable `externalMethod` found (see §5). |
| `IOHIDFamily` | 45/34 | `0xa110ca8` … | shared type-2 tables already audited (row 20). |
| `AppleM68Buttons` | 28/23 | `0x91acbe4` … | generic IOHID client; closed (row 19). |
| `apfs` | 30 | `0xaa6ad34` | APFS user client is not app-openable at uid 501. |
| `AppleH16CameraInterface` | 37/22 | `0x8dbb938`/`0x8d959e0` | huge bodies (`>4 KB`); camera path is entitlement-gated, not uid-501 deliverable. |

None of the newly enumerated dispatchers exposes an args-derived index or length
to a memory access beyond the handlers already closed in row 19 and the ANE/HID
rows. The census therefore adds **no** new app-reachable surface.

## 5. AGX `fn 0x849cb34` — ARGS-indexed struct access, UNREFERENCED ([O])

The one genuinely new *shape* the census surfaced is AGX `fn 0xfffffff00849cb34`
(15-selector switch on the **return of a callee**, not on `w1`):

```text
fffffff00849cb34  pacibsp
fffffff00849cb5c  mov w8, #0x240
fffffff00849cb60  mov w9, #0x210
fffffff00849cb64  madd w8, w1, w8, w9     ; off = w1*0x240 + 0x210   (NO bound on w1)
fffffff00849cb68  add x9, x0, x8
fffffff00849cb6c  ldr x8, [x9, #0x5e0]     ; read this[0x210 + w1*0x240 + 0x5e0]
fffffff00849cb70  cbz x8, #0xfffffff00849dc5c   ; only a null check
...
fffffff00849cc24  bl  #0xfffffff0084b1b90  ; -> returns the switch selector in w0
fffffff00849cc28  cmp w0, #0xe
fffffff00849cc2c  b.hi ...
fffffff00849cc50  br  x16                  ; 15-way switch
```

`w1` is used as a stride-`0x240` array index with no range check. If `w1` were a
caller scalar on an app-reachable path, that is an OOB read/write base. **It is
not reachable statically:** a whole-file scan finds
**zero** chained-fixup references, **zero** `adrp`+`add` producers, and **zero**
direct `bl`/`b` to `0x849cb34` (the low-32 chained pattern `0x01498b34` has 0
occurrences anywhere in the 78 MB file). Same class of result as the AGXG14P
off-by-one in `GREY_AREAS` §330/§331: a real-looking body that nothing branches
to. If `w1` is an internal `[this+..]` value, it is not app-controlled. Grade:
**unreferenced / reachability unproven — not a lead.**

## 6. Verdict

1. The "527 inline switches" are **not** a repository of hidden `externalMethod`
   overrides. They are dominated by internal switches and leaf accessors; the
   largest app-openable one is a field getter (§2).
2. The genuine app-reachable inline `externalMethod` dispatchers are exactly the
   set in §4, all already enumerated and audited by the data-table/vtable passes
   (row 19) or the fuzzcoverage passes (M2Scaler). No new app-reachable
   args-derived index/length/output was found.
3. The one new unbounded ARGS-index shape (AGX `0x849cb34`) is **unreferenced**
   and therefore not a lead.

This closes the item. It does **not** flip `GREY_AREAS` G1: no arbitrary kernel
read or write is demonstrated. Campaign gates remain `kread backend: NONE`,
`kwrite backend: NONE`, uid 501.
