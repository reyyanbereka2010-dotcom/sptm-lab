# The 24B119 fix does not touch the live inlined copies — both-build structural verdict

<!--
[INPUT]: full disassembly of the live-copy pair on both builds
         (24A446: 0x8971c20 / 0x8972c58; 24B119: 0x8981cb4 / 0x8982cec),
         strict structural diff (mnemonics + registers, immediates masked).
[OUTPUT]: this receipt; lab/tmp_work/ane_live_*.asm (four full dumps).
[POS]: round-22 — answers the round's question: the fixed build does NOT gate the
       live mapping path. The gate exists only in the standalone out-of-line copies.
-->

Date: 2026-11-28
Images: `lab/kc/kernel-24A446.decompressed` (device, vulnerable), `lab/kc/kernel-24B119.decompressed` (fixed).
No device operation.

## 1. Method

Full disassembly of both function pairs (bounded by pacibsp entries):

| build | pair 1 | pair 2 |
|---|---|---|
| 24A446 | `0x8971c20` — 1038 insns | `0x8972c58` — 871 insns |
| 24B119 | `0x8981cb4` — 1038 insns | `0x8982cec` — 871 insns |

Three diffs, in increasing strictness: raw (address churn), normalized (absolute
targets masked — only string/global slot immediates differ), and **strict**
(mnemonics + registers, all immediates masked).

## 2. Result [O]

```text
strict diff, pair 1: 0 lines
strict diff, pair 2: 0 lines
```

The live copies are **instruction-for-instruction identical across builds**. The
symbolIndex site is at the identical line position in both (line 121–129):

```asm
0x8982ecc  ldr   w8, [x11]         ; 24B119 — same as 0x8972e38 on 24A446
0x8982ed0  lsl   x8, x8, #9
0x8982ed4  cmp   x8, w8, sxtw      ; overflow idiom only
0x8982ed8  add   x1, x10, w8, sxtw ; table + symbolIndex*0x200
...
0x8982eec  ...                     ; feeds bl 0x8abb654 with w2 = 0x200
```

The `#0x48` loads present in the live copies (`ldr w8,[x21,#0x48]` etc.) appear at
identical positions in both builds — pre-existing loop-count reads, not the
totInputBuffers gate. No `cmp idx,count; b.hs` exists anywhere in either live copy on
either build.

## 3. Verdict

**The fixed build does not gate the live inlined mapping path.** The 24B119 gate
(`ldr w8,[x22,#0x48]; cmp w19,w8; b.hs → error`) exists only in the standalone
out-of-line `processInput/OutputBufferMappingInfo` copies (which grew 358→434 and
354→430 insns and have zero static references). Since a source-level check would have
propagated to every inlined copy, the live pair must come from a different source
function that the fix did not touch.

Two readings, both open:

1. The live path is not reachable with file-controlled `symbolIndex` (its records are
   kernel-sanitized or come from a different program source) — then the standalone
   functions are the CVE's real surface and the dispatch mechanism that reaches them is
   still unidentified (my reference search may be incomplete).
2. The live path is reachable with file-controlled `symbolIndex` — then the A-build
   device is exploitable through it, and **27.2 would remain exposed on the same path**
   (an unfixed sibling, the same class the lead repo catalogs).

Deciding between them is the reachability walk (selector chain from
`H11ANEInUserClient`, with the corrected entry model: this kext has `bti c` function
entries, so pacibsp-only bounding mis-sizes functions).

## 4. Consequence for the campaign

On the device build (24A446) both copies — standalone and inlined — are
ungated-shaped, so the trigger campaign targets whichever the reachability walk
confirms. The `×0x200` site feeds a 0x200-byte call (`bl` with `w2 = #0x200`), so the
primitive, if reachable, is larger than the 4-byte storeback: a 0x200-byte block
operation at `table_base + symbolIndex*0x200`.

## 5. Reproduce

```sh
diff <(awk -F'\t' '{o=$3; gsub(/#0x[0-9a-f]+/,"#I",o); print $2"\t"o}' lab/tmp_work/ane_live_24A446_fffffff008972c58.asm) \
     <(awk -F'\t' '{o=$3; gsub(/#0x[0-9a-f]+/,"#I",o); print $2"\t"o}' lab/tmp_work/ane_live_24B119_fffffff008982cec.asm)
```
