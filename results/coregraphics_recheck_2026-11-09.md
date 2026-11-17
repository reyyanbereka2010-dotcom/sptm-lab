# CoreGraphics recheck — 24A446 versus 24B156

Date: 2026-11-10  
Target: iPhone14,6 / A15 / iOS 27.0.1 (24A446), compared with 27.2.1 (24B156)

## Verdict

The CoreGraphics delta is a security-fix cluster, not a new kernel-facing regression.
Confidence: high for the PDF shading fix, medium-high for the CMap fix, and
medium-high for localizing the font fix to the parser library.

The local framework diff adds the security strings `CG-SEC-187882049` and
`CG-SEC-187882136`. The linked independent research reproduces the Type-5 shading
crash on 24A446 and shows the 27.2 gate and behaviour change. Its device is A19/iPhone
17 Pro, so it confirms the 24A446/24B115 code path but is not a substitute for an A15
device result.

## Root causes in the old build

### CVE-2026-112611 — Type-5 PDF shading

The pre-fix draw path accepts a function range dimension `R` that does not match the
colour-space component count `nc`. It then writes `R` doubles into storage sized for
`nc` components. With `nc=1` and `R=136`, the write overruns the mesh record and
corrupts live stack state. The controlled 1.0/2.0 crash addresses in the linked logs
are consistent with the overwritten pointer being dereferenced later.

24B156 adds the parse-time condition `nc <= 4 && R == nc` and emits
`CG-SEC-187882049` on rejection.

### CVE-2026-112610 — used-CMap dimension handling

The patched `_cmap_convert` path clamps a decoded codespace dimension to four, widens
its output slots, and falls back to identity on mismatch (`CG-SEC-187882136`). The
residual `_csr_create` copy loops into four-byte stack areas appear instructionally
unchanged in the linked 27.0.1→27.2 comparison, but the tested embedded-CMap vehicle
did not reach them. That remains a static lead, not a demonstrated device crash.

### CVE-2026-113950 — font parser

The A15 shared-cache extraction shows that the relevant implementation is split
between CoreGraphics' public font-loader entry points and
`FontServices.framework/libFontParser.dylib`. The CoreGraphics entry points
`_CGFontCreateWithDataProvider`, `_CGFontCreateFontsFromData`,
`_CGFontCreateWithParserFont`, and `_load_font` retain the same inferred sizes and
instruction counts across A446 and B156. The parser library does not: 71 common
functions change inferred size, including Type 1/CFF charstring handling,
`TFont::CreateFontEntitiesForFile`, and
`TBufferedCharStringStreamingContext::ProcessCharString`.

The most security-relevant structural change is the addition of local
`TBufferedCharStringStreamingContext::Push` and `Pop` helpers in B156. `Push`
rejects a depth at or above `0x18` before indexing a fixed operand array, while
`Pop` rejects an empty stack and validates the resulting index before loading.
The changed charstring interpreter routes many stack operations through these
helpers and adds additional index/depth checks. This is consistent with an
out-of-bounds write fix in a font charstring/operand-stack path, but the exact
pre-patch source-level condition and the precise CVE-to-function mapping are not
proven from stripped binaries alone.

This is a process-memory issue in the app or renderer using the parser. It is not a
kernel read/write primitive, pointer disclosure, uid-0 transition, or evidence of
an IOKit/Mach privilege crossing.

## Reachability and boundary

The Type-5 path is reachable from an ordinary sandboxed app through `CGPDFDocument`
and drawing APIs; QuickLook-style preview can move the crash into a separate renderer
process. This is a userspace CoreGraphics memory-corruption path. It does not provide
kernel read/write, uid 0, or an IOKit/Mach privilege crossing by itself.

## Regression check

No removed bounds check, new privileged IPC entry point, or weakened validation was
visible in the framework diff. The added PDF encryption symbols and `CGPDFPageSetObjectForKey`
look like API/feature work, not a kernel-facing change. The removed `lzw_decoder_create`
symbol is insufficient to classify the font fix without the binaries or a localized
function diff.

## Next inspection targets

1. Confirm the exact caller chain from `_CGFontCreateWithDataProvider`/`_FPFontCreateWithData`
   into the changed parser stack helpers, using symbol references and a benign valid font.
2. Compare the A15 24A446 and 24B156 Type-5/CMap paths directly; do not infer A15
   behaviour solely from the external A19 receipt.
3. Trace callers of `_CGPDFShadingType5Init`, `_cmap_convert`, and `_csr_create` to
   identify the exact sandboxed document/font vehicles.

Evidence: `.analysis/27.2.1_24B156/diff/a446_to_b156/27_0_1_24A446_vs_27_2_1_24B156/DYLIBS/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics.md`;
`results/cg_shading_oop_crash_2026-10-29.txt`; `results/cve_2026_112611_adapter_replay_2026-11-08.md`;
external receipt: https://github.com/SKVLENT/iOS27-Research-Exploits/tree/main/research/18-cg-pdf-shading
