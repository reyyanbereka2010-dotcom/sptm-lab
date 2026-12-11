<!--
[INPUT]: depends on the pinned 24A446, 24B119, and 24C5037i
        kernelcaches; the verified CoreGraphics, ImageIO, PDFKit, and
        FontParser diff receipts; the 183-file PDF corpus; the historical
        MiPhone PDF and scaler receipts; and the 2026-11-24 M2Scaler
        dispatch comparison.
[OUTPUT]: records the PDF scalar-conversion recheck, the AppleM2Scaler
          scalar/property and plane-count paths, the matched-build caller
          census, and the exact kernel-R/W boundary.
[POS]: host-only continuation receipt for PDF parsing and scaler leads in
       the kern-rw investigation. It separates userspace parser effects,
       a static scaler object overrun shape, and kernel R/W claims.
-->

# PDF parsing and scalar/scaler re-pin — 2026-11-24

## 1. Core implementation

### Scope and device boundary

The target remains MiPhone, an iPhone SE (3rd generation), iPhone14,6,
iOS 27.0.1 build `24A446`. The live CoreDevice check still reports the phone
as unavailable. This checkpoint is host-only. No helper was installed and no
iOS image was flashed, restored, updated, or moved into recovery.

The word “scalar” is treated as two separate paths:

1. PDF and glyph-rasterizer scalar conversion, including scalar-to-vector
   narrowing and the PDF function-value encoding used by the local probes.
2. AppleM2Scaler scalar/property inputs, including the IOSurface plane-count
   scalar that drives the indexed object writes.

### PDF corpus and parser coverage

The host recheck found 183 PDF files. `pdfinfo` accepted all 183 files with
no parse error. The corpus is valid but heavily concentrated:

| Feature | Observed coverage |
|---|---:|
| Type-5 shading dictionaries | 178 files |
| Type-5 sweep family | 173 files |
| CMap markers | 4 files |
| Type0/CIDFontType2 font markers | 4 files each |
| Embedded TrueType marker | 1 file |
| FlateDecode marker | 1 file |
| Type-4 or Type-6 shading | 0 files |
| DCTDecode or JPXDecode | 0 files |
| ASCII85, ASCIIHex, LZW, RunLength, CCITT, JBIG2 | 0 files |
| ObjStm, XRef stream, Encrypt, Annot, JavaScript, AcroForm | 0 files |

The 173-file sweep uses `/ShadingType 5`, `VerticesPerRow 2`,
`BitsPerCoordinate 32`, and `BitsPerComponent 8`. The sweep varies range
dimension, coordinate count, mesh stream length, and related scalar fields.
It does not represent the missing image-filter, object-stream, or Type-4/6
branches. The zero-count branches remain open, not clean negatives.

### PDF scalar conversion and glyph scaler

The 24A446 CoreGraphics re-pin retains the two distinct conversion forms that
motivated the glyph-scaler lead:

| 24A446 function | Static instruction pattern | Scope |
|---|---|---|
| `_aa_moveto` at `0x183c4e47c` | scalar `fcvtzs w9, d0` and `fcvtzs w10, d0` | floating-point to scalar fixed-point conversion |
| `_aa_lineto` at `0x183c4e74c` | vector `fmla v0.2d`, `fcvtzs v0.2d`, then `xtn v0.2s` | vector conversion followed by narrowing |

The 24A446 image does not contain the newer
`CG-SEC-187882049` or `CG-SEC-187882136` strings. The 24A446→24B156 receipt
adds those strings alongside the Type-5 range-dimension check and the CMap
dimension fallback. The 24C5037i→24B156 CoreGraphics receipt contains only
the internal SDK build-root string change. It does not show a new 27.3
CoreGraphics scalar or PDF-parser body change.

The local `ShadingGen.pdfData` path was also re-pinned from its source and
the built helper's DWARF call site. Its scalar encoding is:

```text
P = Double(bitPattern: 7)
C1[k] = Double(bitPattern: bits) / P
integer output when rounded and abs(value) < 1e15
otherwise %.17f output
```

The final helper call uses `r = 98`. The re-pin did not show a key/value
inversion or a generic 32-bit truncation in this PDF-value builder. That
does not make the Type-5 family safe: the mismatched range dimension still
produces a userspace coverage/mesh corruption family on 24A446. It means the
scalar-to-PDF encoding itself is not the missing kernel address selector.

The exact Calif CVE-2026-86950 font/PDF vehicle remains a clean negative for
the tested 24A446 `pdfdraw`, QuickLook, and font-service runs. The retained
scalar/vector pattern keeps broader glyph-scaler reachability open, but the
tested vehicle supplies no crash, disclosure, kernel pointer, or kernel write.

### PDF branch disposition

| Branch | Current result | Required closure |
|---|---|---|
| Type-5 range mismatch | Reproducible userspace crash/corruption family; bounded userspace read/write receipts exist | Keep as userspace-only positive; no kernel R/W promotion |
| Type-4/6 shading | Static hardening family, no local vehicle | Matched valid/malformed range pairs and a renderer receipt |
| CMap dimension mismatch | Newer-build gate; exact local controls survived | Nested, multibyte, and `usecmap` mutations |
| Type-1/CFF stack | New Push/Pop helper family in 24B156; benign CFF control survived | Adversarial stack-depth and counter seed |
| JPXDecode | Static ImageIO bounded-read fix | Malformed JPX stream wrapped in a PDF |
| DCTDecode/JPEG metadata | Static ImageIO bounds candidate | Malformed APP1/thumbnail stream wrapped in a PDF |
| Object/xref/encryption/forms/actions | No corpus coverage | Structural pairs with non-executing observation |

No row above crosses from a userspace parser into arbitrary kernel read or
write. The current PDF result is a real userspace bug family plus open parser
coverage, not a kernel-R/W backend.

### AppleM2Scaler scalar/property path

The historical 24A446 `scalerfuzz` receipt covered all 12 exact legacy
selector shapes. The separate `scalerprops` receipt exercised accepted and
rejected non-null property dictionaries with 64x64 surfaces. Accepted
`dither-0`, `dither-3`, and eight-bin histogram cases returned without a
destination-canary change. Invalid dither, histogram, communication-entry,
and five-entry cases returned `kIOReturnBadArgument` with the canary intact.
These are scoped device negatives for the tested property and selector
shapes. They are not proof that every scalar value or every selector is safe.

The high-value scalar defect remains the plane count in
`AppleM2ScalerCSCHalMSR::setTransformFormat`:

```text
24A446: IOSurface field +0x98 -> raw loop count
         loop stores into object +0x298 + i*4
         loop stores into object +0x2a4 + i*4
24B119: same raw-count loop shape
24C5037i: cmp w0,#2; b.hi; ... mov w0,#3
           effective count = min(original count, 3) for nonzero values
```

In 24A446 the two arrays at `+0x298` and `+0x2a4` are three 32-bit entries
apart. A count greater than three therefore produces an intra-object and then
out-of-object indexed write shape. This is a genuine static write defect in
the old scaler object layout. It is not yet an app-deliverable kernel write.

The matched 24A446↔24C5037i dispatch re-pin found:

| Check | 24A446 | 24C5037i |
|---|---:|---:|
| chained-fixup refs to the method | 25 | 25 |
| direct `bl`/`b` callers | 0 | 0 |
| register-tracked `vptr+0x140` sites | 6 | 6 |

The six register-tracked sites remain the same AM2S methods. The 27.3 change
does not add a caller or a new dispatcher. The whole-image receiver census
also found no non-AM2S materialization of an AppleM2Scaler Hal vtable. The
plane-count scalar is therefore a closed host-only reachability negative for
the uid-501 path in the pinned fileset, with only empirical residuals for a
runtime-loaded non-fileset component or an unobserved cross-kext call.

The selector-17 panic is separate. Its receipt has `x0 = 0`, `far = 0x8`,
and a null-lock fault. It proves a reachable null-UAF/DoS schedule. It does
not prove that the scalar path supplied a reclaimed object, an attacker-chosen
kernel pointer, or an arbitrary value.

### Kernel-R/W boundary

This re-pin produces no arbitrary kernel read and no arbitrary kernel write.
The standing ledger remains:

```text
kread backend: NONE
kwrite backend: NONE
target proof: CLOSED
```

The existing decmpfs and `csops` results remain bounded disclosure positives.
The PDF Type-5 and M2Scaler findings do not select a kernel address or value.

## 2. Taste self-check

- The PDF corpus count is separated from semantic branch coverage.
- A scalar conversion pattern is not treated as proof of reachability.
- A newer-build clamp is not treated as proof that the old scalar is
  user-deliverable.
- Device receipts are historical and scoped because the live phone is
  unavailable.
- The null-UAF panic is kept separate from PDF parsing and from arbitrary R/W.
- No firmware action was performed.

## 3. Suggestions for improvement

1. When MiPhone is available again, run matched Type-4 and Type-6 shading
   range pairs before expanding the existing Type-5 sweep.
2. Add `/JPXDecode` and `/DCTDecode` image streams with malformed and valid
   controls. Record which renderer process owns any crash.
3. Build a Type-1/CFF charstring stack seed that reaches the 24A446
   `TType1Scaler` path and records parser liveness.
4. Keep the M2Scaler plane-count write as a static lead only until a concrete
   app-reachable dispatcher and a bounded object corruption oracle are both
   proven.

