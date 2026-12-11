# ANE program layout and the live (inlined) mapping copy — 24A446 vs 24B119

<!--
[INPUT]: lab/kc/ane_site_diff.py (function localization), full disassembly of
         processInputBufferMappingInfo / makeKernelCopyOfProgramInfo (24A446),
         +0x204-pattern census on both builds, H11ANEInUserClient vtable dump,
         caller/slot/adrp/movz searches across the whole kernelcache.
[OUTPUT]: this receipt; lab/tmp_work/ane_pibmi_full.asm; the pattern censuses.
[POS]: round-21 — the mapping-record layout pinned, the LIVE code path identified
       (the standalone functions are unreferenced out-of-line copies), and the
       entry-model defect (bti c prologues) that caused the dead-end walk recorded.
-->

Date: 2026-11-28
Images: `lab/kc/kernel-24A446.decompressed` (device, vulnerable), `lab/kc/kernel-24B119.decompressed` (fixed).
No device operation.

## 1. Record layout on 24A446 [O]

From `processInputBufferMappingInfo` (entry `0xfffffff0089cef8c`) and
`makeKernelCopyOfProgramInfo` (entry `0xfffffff008980664`):

```asm
; makeKernelCopyOfProgramInfo:
0xfffffff008980710  ldr   x1, [x20, #0xd8]     ; source = the file's program-info bytes
0xfffffff008980720  bl    0x8a852a8            ; memcpy into the fresh kernel allocation
0xfffffff008980728  cmp   w10, #0x100          ; procedure count <= 256
0xfffffff008980744  mov   w12, #0xb40          ; procedure record stride
0xfffffff00898074c  cmp   x22, x10             ; declared size must cover the records
; processInputBufferMappingInfo:
0xfffffff0089cefc0  mov   w9, #0xb40
0xfffffff0089cefc4  umull x9, w5, w9           ; proc * 0xb40
0xfffffff0089cefc8  add   x9, x9, #0x600       ; mapping region
0xfffffff0089cf00c  umaddl x9, w11, w12, x9    ; + inputIdx * 4
0xfffffff0089cf010  add   x9, x9, #0x204       ; mappingRecord[inputIdx].symbolIndex
0xfffffff0089cf050  ldr   w22, [x10]           ; symbolIndex (file-controlled)
```

The kernel copy is a body `memcpy` of file bytes; only counts and the declared size are
validated. The attacker controls `symbolIndex` (a u32 at `proc*0xb40 + 0x600 + 0x204 +
inputIdx*4`) through the ANE program submitted with the model.

## 2. The standalone functions are unreferenced; the live code is inlined [O]

`processInputBufferMappingInfo`, `processOutputBufferMappingInfo`,
`makeKernelCopyOfProgramInfo`, `programLoadFromMachuFile`, `createInputBuffers`,
`createOutputBuffers` have **zero static references in the entire kernelcache**:
no `bl`, no tail `b`, no `bti`-form call, no vtable/GOT slot (whole-file low-30-bit slot
search, encoding ground-truthed on the `ANEDeviceInterface` vtable), no `adrp+add`,
no `movz/movk`, nothing in `__TEXT` stubs. They are out-of-line copies. The live logic
is inlined elsewhere; the clearest live copy on 24A446 is `0xfffffff008972c58`:

```asm
0xfffffff008972e18  umull  x11, w23, w11       ; proc * 0xb40
0xfffffff008972e1c  add    x9, x11, w9, uxtb #2
0xfffffff008972e20  add    x9, x9, #0x204      ; mapping record
0xfffffff008972e38  ldr    w8, [x11]           ; symbolIndex
0xfffffff008972e3c  lsl    x8, x8, #9          ; x 0x200
0xfffffff008972e44  add    x1, x10, w8, sxtw   ; table + idx*0x200  — no count gate
```

The loader chain begins at `0x89826b4` (which logs with the `programLoadFromMachoFile`
string) → `bl 0x8981d24` (the real loader; its entry is `bti c`, not `pacibsp`).

**Open, not claimed**: the 24B119 counterpart of the live copy (`0x8982cec`) shows the
same ungated shape at `0x8982ecc–0x8982ed8`, but I have not read the whole function —
the fix could gate the records upfront. Whether 27.2 still exposes the live path is an
open question, and it is the next thing to settle. The B-build gate I verified earlier
lives in the *standalone* functions only.

## 3. Entry-model defect (recorded, affects tooling)

Function bounding by `pacibsp` only is wrong: this kext mixes `pacibsp` and `bti c`
prologues (`0x8981d24`, `0x89c2590` are `bti c` entries). All "no callers found"
results from pacibsp-bounded walks are unreliable; the raw bl/b scans (instruction-level)
are unaffected. Future walks must treat `0xD503245F` (`bti c`) as an entry marker too.

## 4. User client (app-side reachability, partial) [O]

`H11ANEInUserClient` — vtable `0xfffffff007dcde18`, ~287 slots, no `externalMethod`
override (slot [168] resolves to kernel text, the inherited `IOUserClient::externalMethod`),
so dispatch goes through the IOUserClient external-method machinery. Own methods in
H11ANE text at slots [0], [1], [7], [14], [86], [87], [172], [173], [178], [186], [190],
[191], [203], [209], [210], [216], [223]. The selector that reaches the program-load
chain is not yet identified.

## 5. State

No store has been driven; `address_select_implemented` stays `[]`. The trigger campaign
targets the LIVE path (`0x8972c58`-family), not the standalone copies.

## 6. Reproduce

```sh
~/pwnenv/bin/python lab/kc/ane_site_diff.py --out lab/tmp_work
~/pwnenv/bin/python lab/kc/va_disasm.py lab/kc/kernel-24A446.decompressed 0xfffffff008972e10 24
```
