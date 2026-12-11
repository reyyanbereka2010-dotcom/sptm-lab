
<!--
[INPUT]: depends on the 24A446, 24B119, 24B156, and 24C5037i
        CoreGraphics, ImageIO, PDFKit, and FontParser diff receipts;
        the repository PDF corpus; the PDF device matrix; and the
        MiPhone panic receipt; and the register-verified Type-5
        controlled-read/write receipt.
[OUTPUT]: records the full PDF-stack audit, device positives, clean
          negatives, static positives, bounded userspace read/write
          evidence, coverage gaps, and the kernel-R/W boundary.
[POS]: system-wide PDF-parser audit receipt for the kern-rw investigation.
       It separates CoreGraphics, ImageIO, and FontParser userspace
       findings from kernel R/W claims.
-->

# Full PDF parser audit on iOS 27.0.1 — 2026-11-23

## 1. Core implementation

### Result at a glance

This audit covers the PDF-related evidence currently present in the
repository. It is exhaustive over the pinned diff receipts, the local PDF
corpus, and the completed MiPhone runs. It is not a claim that an arbitrary
PDF can exercise every Apple parser branch.

| Area | Current result | Classification |
|---|---|---|
| CoreGraphics Type-5 shading range mismatch | R >= 8 repeatedly terminates the in-process helper on 24A446; the older register receipt also proves a bounded userspace qword read and patterned write | CLEAN POSITIVE [D] for userspace qread, patterned qwrite, and DoS; no kernel R/W |
| CoreGraphics Type-4 and Type-6 shading | The 24B156 diff contains the same semantic fix family, but no Type-4/6 device seed exists | STATIC POSITIVE [O], reachability open |
| CoreGraphics used-CMap dimension mismatch | 24B156 adds a dimension gate and identity fallback; all exact local CMap vehicles survived | STATIC POSITIVE [O] plus CLEAN NEGATIVES [D] for the tested vehicles; residual family open |
| FontParser Type-1/CFF operand stack | 24B156 adds named Push/Pop helpers; the benign embedded-CFF control survived | STATIC POSITIVE [O] plus CLEAN NEGATIVE [D] for the control; adversarial reachability open |
| CoreGraphics glyph scaler | 24A446 retains the publication's scalar/vector conversion pattern; the exact Calif trigger survived all tested vehicles | STATIC POSITIVE [O] plus CLEAN NEGATIVE [D] for that trigger; reachability open |
| ImageIO JPEG2000 path from PDF /JPXDecode | 24B156 adds bounded codestream reads and bounded block accessors | STATIC POSITIVE [O] for a userspace over-read fix; device PDF test pending |
| ImageIO JPEG APP1/thumbnail metadata | 24B156 adds offset, marker-length, short-read, and GPS bounds checks | OPEN [I] static candidate; the corpus has no /DCTDecode vehicle |
| Other PDF filters, object streams, xref, encryption, forms, and actions | No local adversarial coverage; some filter bodies are unchanged in the A→B diff | OPEN [I], not clean negatives |
| AppleM2Scaler/IOSurface panic | Backtrace is IOSurface → IOGPUFamily → AGXG14P, with x0=0 and far=0x8 | SEPARATE CLEAN POSITIVE [D] for kernel null-UAF/DoS; not PDF |

The current evidence finds a reproducible PDF userspace crash family, a
bounded Type-5 userspace read/write family, and several version-diff-revealed
parser hardening sites. It does not find a PDF path to arbitrary kernel read
or arbitrary kernel write. The current status remains "kread backend: NONE",
"kwrite backend: NONE", and "target proof: CLOSED".

### Scope and version anchors

The device is MiPhone, an iPhone SE (3rd generation), iPhone14,6, A15,
iOS 27.0.1 build 24A446. The existing helper was used over USB. No iOS
image was installed, flashed, restored, or updated.

The principal static comparison is 24A446 against 24B156. The available
27.3-beta comparison (24C5037i against 24B156) shows a CoreGraphics
build-root change rather than a new CoreGraphics PDF parser body change.
The CoreGraphics PDF hardening listed below therefore carries into that
comparison, subject to the limits of the textual diff receipts.

The audit includes CoreGraphics PDF objects, streams, filters, shading,
CMap and font consumers, ImageIO image streams reachable from PDF, the
FontServices parser, and the PDFKit/QuickLook wrappers represented by the
local receipts.

### Local corpus coverage

The repository contains 183 PDF files. A byte-token inventory found:

| Token or feature marker | Files |
|---|---:|
| /DeviceGray | 177 |
| /DeviceCMYK | 1 |
| /Type0 | 4 |
| /CIDFontType2 | 4 |
| /CMap | 4 |
| /FlateDecode | 1 |
| /TrueType | 1 |
| ASCIIHexDecode, ASCII85Decode, LZWDecode, RunLengthDecode | 0 |
| CCITTFaxDecode, JBIG2Decode, DCTDecode, JPXDecode | 0 |
| ObjStm, XRef, /Encrypt, /Annot, /JavaScript, /AcroForm | 0 |
| /Type4, /Type6 | 0 |

This is a byte-token inventory, not a semantic PDF parse. It proves that the
current local corpus cannot provide clean negatives for the zero-count
branches. The corpus is dominated by the Type-5 shading lead and its
controls.

### A. CoreGraphics Type-5 shading: confirmed userspace positive

The minimal generated family uses a /DeviceGray Type-5 mesh with one
color-space component and a Type-2 function whose range dimension is varied.
The range dimension R is deliberately inconsistent with nc=1 for the
non-control cells.

On 24A446, the in-process helper survived R=1..7 and repeatedly lost its
connection during draw for R=8,16,32,64,136. The journal recorded a PRE
entry without a POST entry for the terminating cells. The out-of-process
QuickLook result was non-monotonic, so it is not used as the primary oracle.

The public CVE-2026-112611 seed also produced one new
QuickLookUIExtension crash, but the pulled receipt did not prove WnR=1
or a controlled far value. That result is kept as a scoped renderer-crash
positive, not as a process write primitive. It is distinct from the older
app-built Type-5 receipt below, which has its own frame and readback proofs.

The 24B156 CoreGraphics diff adds the explicit security string:

~~~text
CG-SEC-187882049: invalid function for type 5 shading
(range dimension does not match color space).
~~~

The surrounding diff adds the nc <= 4 and R == nc validation before the
Type-5 function is used. The old behavior is therefore a real userspace
memory-safety defect on the tested 24A446 path. The range-sweep effect is a
renderer/helper crash. The older controlled receipt proves additional
userspace effects, but no kernel pointer, kernel address, uid transition,
Mach privilege transition, or IOKit memory operation.

#### Existing register-verified userspace read/write receipt

`results/cg_shading_controlled_write_2026-11-02.md` and STATUS items 80–85
contain a stronger, separately staged 24A446 result. The app-built Type-5
path reached the decoded render loop and verified these two bounded
userspace effects:

1. The write path performs `str wzr, [x22,#0xc]` and three index stores. With
   `x22 = V + 16*span`, the observed record is
   `{span, span, span, 0}` at `V + 16*span`. `shading fm21 probe 1` pattern-filled
   a mapped heap buffer, planted `V = probeAddress - 0xc`, and read back the
   chosen buffer. Its low dword changed from `0x00001008` to `0`, proving a
   chosen userspace destination and a constrained patterned value.
2. The fake-mesh path reaches `ldr q0, [x9]`. The `fm15`/`fm16` receipts use
   the two-level record relation to make the fault channel expose the qword
   loaded from a chosen userspace address. The known 24A446 CoreGraphics qword
   `0x6db923e9d503237f` at unslid `0x183d741a4` was recovered exactly. This is
   a bounded userspace qword-disclosure oracle, not a kernel read.

The read and write receipts are in-process helper results. The extension
frame map and its entitlement difference remain relevant for reachability,
but no equivalent kernel effect was observed in QuickLookUIExtension. The
construction is not yet a clean surviving arbitrary-value write: the fake
mesh overlaps the vertex-output region, its fields become `1.0`, and the
loop can run away. With `bound >= 3`, the latest device receipts reach the
`ldr q0` phase but report `far=0`.

The recorded explanation was pointer-encoding loss. A host-only arithmetic
check of the literal documented formula gives
`Double(bitPattern: 0x1934241a4) / Double(bitPattern: 7) = 966508604` and
the `%.17f` round trip recovers `0x1934241a4` exactly. Therefore the exact
loss point is unresolved. The retained `ShadingSelftest.o` independently
shows `Double.init(bitPattern:)`, division by the global `P`, and the call to
`ShadingGen.fmtNum` in its `pdfData` path (`0x1bd0`–`0x1be8`), so a generic
`%.17f` precision failure is not a sufficient explanation for this literal.
The remaining candidates are slot-map/default selection, parser conversion,
or a later field transform. Keep this as an open reproduction blocker, not
as a clean negative and not as a settled root cause.

#### Release-archive call-site re-pin [O]

The retained VTDraw release archive provides an independent source-line and
instruction-level check of the generator. Its DWARF maps the `slotBits`
local to the dictionary value at frame offset `-0x90`. At final address
`0x10013d3d4`, source line 743 calls `ShadingGen.pdfData` with `r=0x62`
(`98`), that dictionary, and `pad=0x64` (`100`). This is a host-only
archive observation, not a fresh MiPhone receipt.

Inside the same archive's `pdfData` body, the dictionary value is loaded
directly into a floating-point register, divided by the fixed `7.0`, and
then sent through the integer-or-`%.17f` formatting branches. The dictionary
key is tracked separately for the emitted sample index. The value path
therefore preserves the 64-bit value at this stage; the archive does not
show a key/value inversion or a generic 32-bit truncation in `pdfData`.
The branch-specific `slotBits` construction before the call, the PDF parser's
decimal readback, and any later renderer transform remain unresolved. This
narrows the live `0`/`1.0` loss point without closing the reproduction.

Verdict: clean positive for a bounded userspace qword read and a constrained
userspace patterned write, plus the Type-5 userspace DoS family; clean
negative for arbitrary kernel kread and kwrite. The open Type-5 work is
survival and root-cause reconciliation, not a demonstrated kernel primitive.

### B. Type-4 and Type-6 shading: static positive, device reachability open

The CoreGraphics A→B receipt shows smaller semantic changes in the Type-4
and Type-6 shading paths in the same PDF shading subsystem. The existing
corpus has no /Type4 or /Type6 marker and no generated range-mismatch
seed for either path.

This is a static positive because the newer build changes the validation
family. It is not a device positive. It is not a clean negative because the
relevant inputs are absent. The next discriminator is a matched Type-4 and
Type-6 pair with R=nc controls and deliberately mismatched R values,
tested through the same in-process draw oracle.

### C. CMap and used-CMap dimension handling

The 24B156 CoreGraphics diff adds:

~~~text
CG-SEC-187882136: used-cmap codespace-dimension mismatch contained
                 ... falling back to identity.
~~~

The associated _cmap_convert change clamps the codespace dimension to four,
widens output slots, and uses an identity fallback when the decoded code
count does not match the expected dimension. This is a strong static
indicator of a prior dimension/length safety issue in the CMap consumer.

The exact local vehicles control_cmap.pdf, oracle_cmap_csr8.pdf,
oracle_cmap_csr128.pdf, and oracle_cmap_usecmap.pdf survived the tested
in-process and QuickLook paths. Those are clean negatives for the exact
seeds and exact vehicles. They do not close recursive CMaps, malformed
codespace arrays, multi-byte code transitions, or indirect /UseCMap
compositions not represented by the current corpus.

Verdict: static positive for a fixed CMap safety family; clean negatives
for the exact local inputs; adversarial reachability remains open.

### D. FontParser Type-1/CFF stack handling

The 24B156 libFontParser.dylib diff adds these named helpers:

~~~text
TBufferedCharStringStreamingContext::Push(int)
TBufferedCharStringStreamingContext::Pop()
TType1ToType2CharStringConversionContext::Push(int)
TType1ToType2CharStringConversionContext::Pop()
TType1ToType2CharStringConversionContext::PopCounterValue()
~~~

The same diff adds a Type-1/CFF charstring handler destructor and several
checked-scan helpers. The names and location strongly localize an operand or
conversion-stack hardening change, but a symbol addition does not prove the
exact old instruction or the exact malformed input that reaches it.

The exact Calif glyph-grift trigger and a temporary benign embedded CFF PDF
were exercised on 24A446. The benign CFF/Type-1 control survived direct draw,
a three-second preview, and QuickLook with zero new crashes. The font-service
registration liveness check also survived. No adversarial Type-1/CFF stack
seed has yet produced a controlled parser crash, disclosure, or write.

Verdict: static positive for a parser-stack hardening family; clean
negative for the benign control; adversarial Type-1/CFF reachability remains
open. Do not turn the new symbols into a kernel-R/W claim.

### E. Glyph scaler and the Calif CVE-2026-86950 vehicle

The extracted 24A446 CoreGraphics image retains the publication's distinctive
conversion pattern:

- _aa_moveto contains scalar fcvtzs w9, d0 and fcvtzs w10, d0;
- _aa_lineto contains vector fmla v0.2d, fcvtzs v0.2d, and xtn v0.2s.

The extracted image lacks the newer CG-SEC-187882049 and
CG-SEC-187882136 strings. This is static pre-fix-looking evidence for the
scaler/CMap area. It does not establish that the publication's standalone
ImageIO vehicle reaches the same path through iOS PDF drawing.

The exact vendored 852-byte font and 1,397-byte embedded-font PDF survived:

~~~text
pdfdraw
pdfpreview for six seconds
qltest with zero new crashes
fontprobe registration with an unchanged fontservicesd port
~~~

Verdict: clean negative for the exact trigger through the tested 24A446
PDF, QuickLook, and font-service vehicles. The broader scaler reachability
branch remains open. The result is userspace-only evidence.


### F. JPEG2000 (/JPXDecode) path: static over-read positive

The PDF image path recorded in the status evidence is:

~~~text
CGImageCreateWithCGPDFStream
  -> CGImageCreateWithJPEG2000DataProvider
  -> ImageIO JPEG2000 reader
~~~

The 24B156 ImageIO diff changes kd_block_reader::get_bytes from 216 to
280 bytes and adds a limit field and sticky error state. The newer logic
clamps the byte-stuffing window to the smaller of the requested end, 39
bytes, and the input limit. kd_block::retrieve_data grows from 768 to 848
bytes and adds bounded-pointer state plus a per-block flag.

This is strong static evidence of a codestream over-read fix. The bounded
window is a userspace information-disclosure/DoS boundary, not an arbitrary
write or kernel access. It is PDF-reachable in principle through /JPXDecode,
but the local corpus contains no /JPXDecode PDF and no device JP2-in-PDF run
has been completed.

Verdict: static positive for a PDF-reachable userspace over-read family;
device reachability is open. Keep it separate from the Type-5 crash and from
kernel R/W.

### G. JPEG APP1/EXIF/embedded-thumbnail readers: open static family

The 24B156 ImageIO diff changes these relevant functions:

~~~text
_JPEGFile::processData
_APP1::processAPP1Emb
IIO_Reader_LibJPEG::initThumbnail
CGImagePluginInitThumbJPEGAtOffsetWithOptions
ReadUserComment
IIO_Reader_AppleJPEG::initThumbnail
~~~

It adds bounds-oriented strings for thumbnail offset plus length, marker
offset and length, short reads, and oversized marker lengths. The A→B symbol
delta also adds GPSCopy::checkCapacity, pointerToOffset,
read32Unchecked, and checkInitializedLength, while removing the older
GPSCopy::read32 symbol.

These changes identify a credible JPEG metadata hardening family. A JPEG
stream can be embedded in a PDF /DCTDecode image, but the current corpus
has zero /DCTDecode markers and no device wrapper receipt. The diff alone
does not prove which malformed JPEG field was reachable from a PDF stream on
24A446.

Verdict: open static candidate. Do not call it a clean negative or a
confirmed PDF crash until a malformed JPEG-with-metadata seed and a matched
control are wrapped in /DCTDecode PDF streams and exercised.

The adjacent _APPx::writeToStream issue is already a confirmed userspace
over-read through a private exported JPEG-writing SPI. It is not a PDF parser
bug: public CGImageDestination re-encodes its own image data, and the
caller-byte path requires the private SPI. It remains documented separately
in results/appx_writetostream_check_2026-11-18.md.

### H. Other PDF filters and document structures

The current CoreGraphics diff and status audit provide these limited static
observations:

- LZW refill and push logic is instruction-identical in the compared build.
- CCITT, ASCII85, ASCIIHex, and PNG-predictor paths show no semantic parser
  change in the recorded comparison.
- JBIG2 has no recorded semantic change in that comparison.
- The PDF lexer, xref, crypt, and general stream-filter chain have no
  recorded security delta beyond the specific CMap and shading changes.
- PDFKit's available diff is mostly editing and metadata API work, not a new
  parser-body fix.
- CoreGraphics adds PDF encryption/password and object-serialization symbols
  in the newer build, but the textual symbol delta alone does not identify a
  memory-safety bug.

These are not global clean negatives. The corpus has no LZW, CCITT, JBIG2,
ASCII85, ASCIIHex, DCT, JPX, object-stream, xref-stream, encryption,
annotation, JavaScript, form, or action vehicle. No claim is made about a
branch that was not represented by a valid input and a runtime oracle.

The remaining PDF branch inventory is:

| Branch | Current status | Required evidence for closure |
|---|---|---|
| LZW, RunLength, ASCII85, ASCIIHex | Open coverage gap despite unchanged A→B body | Valid malformed inputs, controls, and a direct-draw receipt |
| CCITT and JBIG2 | Open coverage gap | Valid image streams and a renderer/QuickLook receipt |
| DCTDecode JPEG metadata | Open static ImageIO lead | Wrapped malformed JPEG seeds plus matched controls |
| JPXDecode | Open static ImageIO lead | Malformed codestream PDFs plus matched controls |
| Type-4 and Type-6 shading | Open static CoreGraphics lead | Range-dimension sweeps and a direct-draw oracle |
| Type-1/CFF charstrings | Open static FontParser lead | Stack/recursion mutations and a parser-liveness receipt |
| Object streams and xref streams | Untested | Valid and malformed structural pairs |
| Incremental and linearized files | Untested | Valid structural pairs with mutation receipts |
| Encryption and password revisions | Untested | Valid encrypted controls and malformed parameter pairs |
| Annotations, forms, actions, and JavaScript | Untested | Parser-only inputs with a non-executing observation boundary |
| ICC, masks, soft masks, and nested image resources | Untested | Valid and malformed resource graphs |

### I. Panic separation

The panic reported after the recent run is:

results/iosurface_reclaim_miphone_2026-11-18/devruns/m2scaler_filtered_ring_2026-11-23/panic-full-2026-11-23-185615.0002.ips

Its register state includes x0=0, far=0x8, and esr=0x96000005. Its
backtrace contains com.apple.iokit.IOSurface, com.apple.iokit.IOGPUFamily,
and com.apple.AGXG14P. It contains no CoreGraphics, PDFKit, ImageIO, or
FontParser frame.

That receipt is a clean positive for the separate AppleM2Scaler/IOSurface
null-UAF/DoS schedule and a clean negative for controlled replacement,
arbitrary kread, and arbitrary kwrite in that run. It is not evidence that a
PDF parser reached the kernel panic. No new PDF crash-pressure run was
started after classifying the receipt.

### J. Kernel-R/W boundary

All confirmed PDF effects are in userspace renderer or parser processes. The
available receipts show no:

- kernel address read oracle;
- kernel address write oracle;
- caller-selected kernel pointer or value;
- uid/euid transition;
- Mach or IOKit privilege transition;
- PDF-to-kernel IPC/shared-memory bridge with a proven unsafe invariant.

The Type-5 family now has a bounded userspace qword read and a constrained
patterned userspace write, in addition to the coverage/shading corruption.
The CMap and FontParser hypotheses concern userspace parser state. The JPX
and JPEG findings concern userspace decoder buffers. None supplies a kernel
object or an arbitrary kernel address. The kern-rw ledger therefore remains:

~~~text
kread backend: NONE
kwrite backend: NONE
target proof: CLOSED
~~~

### Evidence index and remaining leads

Primary receipts:

- results/pdf_parser_miphone_matrix_2026-11-23.md
- results/cg_shading_controlled_write_2026-11-02.md
- results/coregraphics_recheck_2026-11-09.md
- results/appx_writetostream_check_2026-11-18.md
- results/iosurface_m2scaler_filtered_ring_2026-11-23.md
- results/catalogue_sweep_2026-10-29.txt
- .analysis/27.2.1_24B156/diff/a446_to_b156_verified_2026-11-22/.../CoreGraphics.md
- .analysis/27.2.1_24B156/diff/a446_to_b156_verified_2026-11-22/.../ImageIO.md
- .analysis/27.2.1_24B156/diff/a446_to_b156_verified_2026-11-22/.../libFontParser.dylib.md

The leads remain open rather than silently closed:

1. Reconcile the Type-5 pointer-token path against the exact live frame values,
   then obtain a surviving in-process render before any extension retest.
2. Generate matched Type-4 and Type-6 range-dimension pairs.
3. Generate real /JPXDecode PDFs with malformed and truncated codestreams.
4. Wrap malformed EXIF/JPEG-thumbnail seeds in /DCTDecode PDFs.
5. Mutate Type-1/CFF charstring stack depth, recursion, and counter values.
6. Expand CMap tests to nested and multi-byte /UseCMap compositions.
7. Add object streams, xref streams, incremental updates, linearization,
   encryption, annotations, forms, and actions with controls.

These are later-investigation items. They are not presented as positives,
and their absence is not presented as a clean negative.

## 2. Taste self-check

The report keeps four evidence levels separate:

- A device crash is not promoted to a write primitive without a pulled
  crash record or another controlled address/value oracle.
- A newer-build fix is not treated as proof that an old input is reachable.
- A surviving control closes only the exact input and vehicle tested.
- An absent corpus branch remains open rather than being called clean.

## 3. Suggestions for improvement

The remaining ImageIO, document-structure, Type-4/6, and adversarial
Type-1/CFF leads are intentionally open. The next highest-value work is
coverage expansion with matched controls. If the objective remains kernel
R/W, require an independently demonstrated kernel-facing invariant before
promoting any PDF result into the kern-rw campaign.

