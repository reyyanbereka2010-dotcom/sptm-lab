# Is the CoreGraphics type-5 shading bug patched in 27.2.1? (build 24B156)

Date: 2026-11-27
Question asked: "quadruple check if the Coregraphics is patched in 27.2.1"

## Answer in one line

The **buggy function is not patched** — `cg_shading_type5_draw` is byte-structurally
identical in 24A446 (27.0.1) and 24B156 (27.2.1). But 27.2.1 **adds a new validation in
the shading *initialisation* path** that our current crafted PDF very likely trips, which
would block the trigger at parse time even though the bug remains.

## Part 1 — the draw function is unchanged (four independent checks)

`_cg_shading_type5_draw`: 24A446 `0x183d741a4`, 24B156 `0x183c5ce60`. Both 751
instructions / 3004 bytes.

| # | Method | Result |
|---|---|---|
| 1 | independent disassembler (llvm-objdump), full text compare | 751 vs 751 instructions; 133 slots differ, all classified |
| 2 | raw instruction bytes | 676/751 words identical |
| 3 | **mnemonic-only stream** (control-flow structure) | **identical** — no instruction added, removed, or changed in kind |
| 4 | every "OTHER"-classified difference inspected by hand (40 of them) | **all 40 are relocations**: branch targets, `adrp`/`add` low-halves, literal-pool offsets (`CGDataProviderCreateWithData`, `CGDataProviderCreateDirect`, `"%s: Invalid size = %jd"` — same strings, moved) |

Guard-instruction census is also unchanged: `cmp 52->52`, `cbz 14->14`, `cbnz 8->8`,
`b.hi 4->4`, `b.ls 1->1`, `tbz 1->1`. A fix would have shown up as an added compare or
branch. There is none.

Family check (method 5a): every sibling is at the same relative offset in both builds —
`draw`→`release` delta `0xBBC` in both — so no function in the type-5 family changed size.

## Part 2 — but 27.2.1 adds a new init-time gate

Method 5b (string set difference) found a string present in 24B156 and absent from 24A446:

```
CG-SEC-187882049: invalid function for type 5 shading (range dimension does not match color space).
```

It is referenced from `_CGPDFShadingType5Init` (24B156 `0x183c5c88c`; in 24A446 the same
function is at `0x183d73c34`). The new code, 24B156:

```
0x183c5caa8: ldr  x9,  [x8, #0x30]
0x183c5caac: ldr  x8,  [x20, #0x58]
0x183c5cab4: ldr  x10, [x8, #0x30]        ; x10 = [shadingFunction + 0x30]
0x183c5cacc: cmp  x9, #0x4
0x183c5cad0: b.hi 0x183c5cb9c            ; x9 > 4        -> CG-SEC-187882049
0x183c5cad4: cmp  x10, x9
0x183c5cad8: b.ne 0x183c5cb9c            ; x10 != x9     -> CG-SEC-187882049
```

In 24A446 the same two upstream comparisons (`cmp x23, x8` / `cmp w8, #0x7` at
`0x183d73e0c` / `0x183d73e1c`) branch to `0x183d73e78`, which **continues** rather than
erroring. In 24B156 those same comparisons branch to `0x183c5caa8` — the new gate. So
27.2.1 does not merely re-word an error: it converts a previously-permissive path into a
rejecting one.

Semantics: `x9` is the colour space's component count, `x10` the created shading
function's range dimension (`[x20+0x58]` is the function made moments earlier by
`_CGPDFShadingCreateShadingFunction`). The gate enforces **components <= 4** and
**range dimension == colour space dimension**.

## Part 3 — does our PDF trip it?

Our construction (`.hermes/cache/scratch/spby_verify/src_heap/JBApp/ShadingSelftest.swift`,
`pdfData(r:slotBits:pad:)`) declares:

```
<< /ShadingType 5 /ColorSpace /DeviceGray /BitsPerCoordinate .. /BitsPerComponent ..
   /VerticesPerRow 2 /Decode [0 200 0 200 0 1] /Function 6 0 R .. >>
<< /FunctionType 2 /Domain [0 1] /N 134 /C0 [r values] /C1 [r values] /Range [r ranges] >>
```

Colour space `DeviceGray` = **1 component**. The function's `/Range` is built as `r`
ranges (`let rng = (0..<r).map { ... }`), r being the slot/count parameter passed on the
command line (`shading hrec <target> 3 3`-style runs use r = 3). So our range dimension is
**r**, while the colour space dimension is **1**.

Under the new gate that is a **mismatch -> rejected at shading init** on 27.2.1, before the
draw is ever reached.

## Confidence

- **Certain:** draw unchanged (4 methods above); the new gate exists with the exact
  conditions quoted.
- **High confidence, not device-confirmed:** our current PDF (range dim r vs DeviceGray 1)
  is rejected by it. This follows from the check's conditions plus our PDF's declared
  parameters; it has **not** been executed against a 27.2.1 device/renderer.
- **Settling it definitively:** render the current crafted PDF through a 27.2.1
  CoreGraphics (voiced as the same QuickLook/Preview path), or re-issue the construction
  with a range dimension matching the colour space and see whether planting still works.

## Consequence for the exploit

The 8-byte read is not "patched" — the bug is still there — but its current trigger is
likely dead on 27.2.1. Making it work there would require a construction whose function
range dimension **equals** the colour space's component count (e.g. a 1-component range
for DeviceGray), and then re-verifying that the planting mechanism still yields arbitrary
bit patterns under that constraint. That is an open, worthwhile question — not a settled
negative.

Method note (new tool): `lab/kc/find_str_refs.py` locates an ADRP+ADD reference to a
string inside a Mach-O DSO and names the enclosing symbol. Its first version silently
missed ~75% of references because it tested the ADRP top byte == 0x90 (which is only the
immlo=0 encoding); the correct field test is `bit31==1 and bits[28:24]==0b10000`.
