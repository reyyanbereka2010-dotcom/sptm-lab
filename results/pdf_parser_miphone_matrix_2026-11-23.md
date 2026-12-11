<!--
[INPUT]: depends on the vendored PDF/font corpus under lab/, the Calif
        CVE-2026-86950 publication, the installed SPBYHelper2 PDF/font
        commands, and MiPhone on iOS 27.0.1 build 24A446.
[OUTPUT]: records static PDF inventory, Type-5 range-boundary tests, CMap
          controls, font-service checks, and the exact CVE-2026-86950 device
          result without converting userspace corruption into kernel R/W.
[POS]: device and host-analysis receipt for the PDF parser branch of the
       kern-rw investigation. It separates parser crashes from kernel oracles.
-->

# PDF parser and glyph-rasterizer matrix on MiPhone — 2026-11-23

## 1. Core implementation

Target: MiPhone, iPhone SE (3rd generation), iPhone14,6 / A15, iOS 27.0.1,
build `24A446`. All device tests used the already-installed
`com.sptm-lab.SPBYHelper2` over USB. No iOS image was installed or changed.

### Corpus and static checks

The corpus contains ordinary one-page PDFs with no JavaScript, encryption, or
forms. The key seeds are:

| Seed | Structure | Host result |
|---|---|---|
| `lab/external_pocs/crash_shading_type5.pdf` | Type-5 mesh, `/DeviceGray`, `nc=1`, function range dimension `R=136` | 1,904-byte valid PDF; intended pre-fix Type-5 crash oracle. |
| `lab/external_pocs/control_shading_type5.pdf` | Same mesh shape with `R=1=nc` | 823-byte valid control. |
| `lab/external_pocs/oracle_cmap_csr8.pdf` | Embedded CMap with 8-byte codespace range | 1,378-byte valid PDF; reachability not assumed. |
| `lab/external_pocs/oracle_cmap_csr128.pdf` | Embedded CMap with 128-byte codespace range | 1,858-byte valid PDF; deterministic static shape, reachability not assumed. |
| `lab/external_pocs/oracle_cmap_usecmap.pdf` | Embedded CMap with `/Identity-H usecmap` and 32-byte range | 1,564-byte valid PDF; exact vehicle tested. |
| `lab/glyph_grift/fonts/trigger.pdf` | Embedded TrueType font, `Tf=1024`, nine composite scaling levels | 1,397-byte valid PDF. |
| `lab/glyph_grift/fonts/trigger.ttf` | Calif CVE-2026-86950 font, `DX=33`, 9-level composite chain | 852-byte valid TrueType font. |
| `cve_2026_112611.pdf` | Large Type-5 document with `R=136`, CMYK geometry, and a 313,344-byte mesh stream | 316,171-byte valid PDF; separate from the minimal Type-5 family. |
| `cff_scaler_control.pdf` | Temporary PDF embedding `/Library/Fonts/SF-Pro-Text-Regular.otf` as a Type 1C font and drawing `A` | 4,151,223-byte valid CFF/Type1 control; not an adversarial seed. |

The Type-5 generator uses four packed vertices, `VerticesPerRow=2`,
`/DeviceGray`, and a Type-2 function whose `C0`/`C1` values are all `1`.
The only varied field in the range sweep is the function range dimension.
The CMap generator validates every xref table before testing.

### Exact Calif CVE-2026-86950 trigger

The vendored generator is the publication's “Great Glyph Grift” vehicle. It
creates a small leaf contour plus a two-point contour at `x=32000`, then uses
nine composite glyphs with an approximately 2x F2Dot14 scale. The PDF embeds
the font and draws glyph `A` at `Tf=1024`.

The publication describes a CoreGraphics anti-aliased path-rasterizer bug:
the floating-point-to-fixed-point conversion used by path operations can
produce different overflow behavior in move and line conversion. The bad
bounding-box result can undersize a userspace coverage buffer, after which
the rasterizer performs a controlled-offset 16-bit increment outside that
buffer. The publication does not describe a kernel address read, kernel
address write, privilege transition, or Mach/IOKit crossing.

### 24A446 IPSW static check

The local `vuln-27.0.1.ipsw` was extracted on the host without contacting or
changing MiPhone. The 24A446 `CoreGraphics` image contains the two instruction
forms that distinguish the publication's pre-fix path:

| Function | 24A446 observation | Meaning |
|---|---|---|
| `_aa_moveto` at `0x183c4e47c` | The no-clip conversion branch uses scalar `fcvtzs w9, d0` and `fcvtzs w10, d0`. | Scalar conversion path. |
| `_aa_lineto` at `0x183c4e74c` | The no-clip conversion branch uses `fmla v0.2d`, `fcvtzs v0.2d`, then `xtn v0.2s`. | Vector conversion followed by narrowing/truncation. |

The extracted image has no `CG-SEC-187882049` or `CG-SEC-187882136` security
strings. This is strong static evidence that the pre-fix conversion pattern
remains in 24A446. It does not prove that the vendored PDF reaches the
`CGGlyphBitmapCreateWithPathAndDilation` vehicle on this device: the exact
trigger survived the tested PDF, QuickLook, and font-service paths. The
static result therefore keeps the global CVE-2026-86950 reachability branch
**open**, while the exact tested trigger remains a clean negative.

The same 24A446 cache was used to extract
`FontServices.framework/libFontParser.dylib`. Its symbol inventory includes
`TType1Scaler`, CFF and Type 1 charstring parsing, and the older `fnt_*`
push/pop routines. It does not contain the
`TBufferedCharStringStreamingContext::Push` and `Pop` helper symbols that
appear as additions in the 24B156 diff. The missing names do not prove that
24A446 lacks the corresponding checks, because the older build can inline the
same logic. The result localizes a FontParser/charstring-stack delta and
identifies a candidate, but no Type 1/CFF PDF seed in the current corpus has
yet produced a controlled parser crash or memory oracle. This remains an
unresolved parser-reachability lead, not a kernel read/write primitive.

### Device results: exact CVE trigger

The exact vendored files were pushed with end-to-end size verification:

```text
trigger.pdf  -> cve86950_trigger.pdf  (1397 bytes)
trigger.ttf  -> cve86950_trigger.ttf  (852 bytes)
```

The following device commands all completed without a helper or renderer
crash:

```text
pdfdraw cve86950_trigger.pdf
  draw returned — SURVIVED on this build

pdfpreview cve86950_trigger.pdf 6
  held 6s and SURVIVED

qltest cve86950_trigger.pdf
  new-crashes 0
```

The journal contains both `PRE` and `POST` entries for the direct draw and the
six-second preview. The font-service control also remained alive:

```text
fontprobe
  valid TimesNewRoman control; fontservicesd port unchanged

fontprobe .../Documents/trigger.ttf
  register(.process) -> true
  fontservicesd port before = 0xa40b
  fontservicesd port after  = 0xa40b
  ORACLE: port unchanged — daemon alive after parsing
```

This is a clean negative for the exact CVE-2026-86950 trigger through the
available iOS PDF, QuickLook, and font-service vehicles on 24A446. It is not a
claim that every CoreGraphics entry point on every Apple platform is fixed;
the publication's standalone ImageIO harness was not installed as a new app.

### Device results: public CVE-2026-112611 read-only target seed

The public Type-5 write-primitive generator was replayed without using a
device address. It generated a 24,509-byte `/DeviceCMYK` document with
`FunctionType 4`, `NOUT=2816`, `VerticesPerRow=64`, and the invalid read-only
target value `0x41414141`. The PDF was pushed through the existing helper and
verified by size.

```text
pdfpreview cve112611_zero_ro.pdf 6
  held 6s and SURVIVED

qltest cve112611_zero_ro.pdf
  new-crashes 1  crashed: QuickLookUIExtension-2026-11

krwprep status
  target proof: CLOSED
  kread backend: NONE
  kwrite backend: NONE
  uid=501 euid=501 gid=501
```

This is a **scoped QuickLook renderer-crash positive** for the public
CVE-2026-112611 vehicle. The available receipt does not include a pulled
crash report proving `WnR=1` and `far=0x41414141`, so it is not promoted to an
address-controlled process write. It is also not a kernel R/W result: the
target value was a non-kernel invalid address, and the helper's kernel oracle
remained closed.

### Device results: CFF/Type1 parser control

To check the remaining FontParser/Type1Scaler vehicle without installing a
new helper, a temporary PDF was built on the host from the existing
`SF-Pro-Text-Regular.otf`. It embedded the font's CFF table as a PDF `/Type1C`
font and drew one ordinary `A` glyph. The file was pushed over the existing
helper path and verified by size before testing:

```text
pdfdraw cff_scaler_control.pdf
  draw returned — SURVIVED on this build

pdfpreview cff_scaler_control.pdf 3
  held 3s and SURVIVED

qltest cff_scaler_control.pdf
  new-crashes 0

krwprep status
  target proof: CLOSED
  kread backend: NONE
  kwrite backend: NONE
  uid=501 euid=501 gid=501
```

This is a clean negative for the exact benign CFF/Type1 vehicle. It confirms
that an embedded CFF PDF can be exercised on 24A446 without a renderer or
font-service death, but it does not prove which internal parser subroutine
handled the glyph and does not close the adversarial Type 1/CFF branch.

### Device results: Type-5 function-range boundary

The generated `/DeviceGray`, `VerticesPerRow=2` family was tested through the
helper's in-process `CGPDFDocument` draw path. The observed boundary was:

| Range dimension `R` | Result |
|---:|---|
| 1, 2, 3, 4, 5, 6, 7 | Helper returned normally; journal recorded `POST ... SURVIVED`. |
| 8, 16, 32, 64, 136 | Helper connection closed during draw; relaunch and `wait` restored the helper. Journal recorded `PRE` without a `POST`. |

This is a deterministic userspace crash family for the exact generated mesh
shape on the tested A15 build. It is not a kernel panic, kernel pointer
disclosure, uid transition, arbitrary kernel read, or arbitrary kernel write.

The out-of-process QuickLook results are renderer-specific and not monotonic
in this run: individual tests produced one new QuickLookUIExtension crash for
`R=8` and `R=136`, zero for `R=7` and `R=64`, while the earlier batch saw
crashes for `R=8`, `16`, and `32`. The in-process boundary is the stronger
repeatable result. QuickLook cache and renderer scheduling are not treated as
an exploit oracle.

The large `cve_2026_112611.pdf` survived both the direct draw and QuickLook
test in this session. Its `R=136` value does not make it equivalent to the
minimal family because its color space, mesh geometry, and stream layout are
different.

### CMap and font controls

The following exact seeds survived both in-process draw and the tested
QuickLook path in this session:

- `control_cmap.pdf`
- `oracle_cmap_csr8.pdf`
- `oracle_cmap_csr128.pdf`
- `oracle_cmap_usecmap.pdf`
- `glyph_grift/fonts/trigger.pdf`

These are clean negatives for the exact vehicles. They do not close every
possible CMap or font-parser path.

## 2. Taste self-check

The Type-5 `R>=8` result is recorded as a userspace memory-corruption/crash
positive only. A process connection loss is not promoted to kernel R/W.

The CVE-2026-86950 result is recorded as a clean negative for the exact
vendored trigger and the tested iOS render paths. The 24A446 IPSW still
contains the publication's pre-fix scalar-versus-vector conversion pattern,
so the static reachability branch remains open. The result does not support
the statement that the vendored trigger is live on this A15 24A446 device.

The font-service port is a same-process liveness check, not a kernel-port
identity or privilege oracle. The font parser did not produce a daemon death,
uid change, kernel panic, or controlled kernel state change.

The PDF branch therefore supplies a reproducible userspace crash family but
no kernel R/W primitive. The CoreGraphics and FontParser leads remain
userspace parser/rasterizer paths until a separate kernel-facing bridge is
demonstrated. Any kernel escalation still needs an independent kernel-facing
bug or a separately proven IPC/shared-memory bridge. The IPC matrix in
`ipc_device_matrix_2026-11-23.md` did not supply that bridge.

MiPhone remained on iOS 27.0.1 / `24A446`. No flash, update, restore, reboot,
or recovery transition was performed.

## 3. Suggestions for improvement

Keep the minimal Type-5 range family as a renderer crash oracle only. If the
goal remains kernel R/W, prioritize an independently reachable kernel sink or
IPC producer invariant rather than treating a CoreGraphics coverage buffer or
FontParser operand stack as kernel memory. The next PDF-side discriminator is
a Type 1/CFF seed that reaches the 24A446 `TType1Scaler`/charstring path and
has a process-liveness oracle. A faithful CVE-2026-86950 reproduction would
also require the publication's ImageIO thumbnail vehicle, followed by a
comparison with the existing PDF draw path.

Publication reference: [Calif, “The Great Glyph Grift”](https://github.com/califio/publications/blob/main/MADBugs/CVE-2026-86950/the-great-glyph-grift.md).

