# DCP/IMF delegated-vtable audit — 24A446

## Scope

This pass closes the coverage gap left by the ordinary `IOExternalMethod`
table audit. The AppleCLCD2/IOMobileFramebuffer path delegates through named
vtable slots in `IOMobileFramebufferShim`, `IOMobileFramebufferAP`,
`UnifiedPipeline2`, and `AppleCLCD2`.

The companion tool is
[`lab/kc/dcp_vtable_audit.py`](../lab/kc/dcp_vtable_audit.py). It is a
read-only static triage tool: it decodes the named vtables, resolves targets
in the two DCP/IMF kexts, and reports register-indexed stores. It does not
invoke a driver, patch a kernel, or generate exploit input.

## Coverage result

- Kernel image: `kernel-24A446.decompressed`
- Named vtable targets: **265 unique**
  - `AppleMobileDispH14P-DCP`: 103
  - `IOMobileGraphicsFamily-DCP`: 162
- Indexed stores found in those targets: **41**
- Local triage hints: 7 near a compare, 34 requiring provenance review
- Device census: **20 openable classes / 32 openable `(class,type)` pairs**

The apparent residuals at `0x9aad5ac` and `0x9aad7a8` are byte-identical
bounded helper bodies used by the selector-78/85 forwarding path. Their
relevant checks and stores are:

1. `w23` is rejected when it is `>= 9`; the indexed pointer array therefore
   has at most eight entries.
2. `x21` is rejected when it is `> 0x1000`.
3. The published output object is `0x106c` bytes. The byte copy starts at
   `obj+0x54` and is at most `0x1000` bytes, ending at `obj+0x1054`, before
   the trailer fields at `0x1054`, `0x105c`, `0x1064`, and `0x1068`.
4. The indexed 8-byte stores land at `obj+0x10 + index*8`, with the index
   bounded by the first check. The byte stores land at `obj+0x54 + offset`,
   with the offset bounded by the second check.

The other reported indexed stores are fixed four- or six-entry pipeline
arrays, bitmap-selected entries with an internal four-entry limit, or arrays
bounded by object-owned count fields. The audit did not identify an
app-controlled index reaching an unbounded kernel destination.

## Device-side status

The current MiPhone helper remains a sandboxed uid-501 process. The fresh
service census reached the display/scaler chain, but no kernel read/write
primitive or uid-0 transition was demonstrated. The static result therefore
does not justify adding a kernel-write stage or changing the device probe
parameters.

## 2026-11-17 addendum — vtable base and sel-10 chain confirmed [O]

A second independent static pass resolved the DCP sub-object vtable base address,
which the 2026-11-09 audit left unlocated (the DATA_CONST scan used `high_byte==0x80`
but the MemDescRelay vtable pointer search turned up 0 hits due to a class-layout
assumption that was wrong — the DCP sub-object is an IOMobileFramebufferAP subclass,
not a MemDescRelay instance).

**Vtable location**: `0xfffffff00802ded0` (357 entries, `__DATA_CONST`, file offset
`0x1029ed0`) [O]. DA discriminant `0xcda1` confirmed by three independent
`autda`+`movk` sites in the disassembly.

**PAC key cross-check** (raw pointer words at the vtable array):

| Slot | Byte offset | Raw word | PAC key | Decoded fn | Matches braa key |
|------|-------------|----------|---------|------------|-----------------|
| 228 | 0x720 | `0x8011769e02a95da0` | `0x769e` | `0xfffffff009a99da0` | ✓ |
| 238 | 0x770 | `0x80115fa602a96d6c` | `0x5fa6` | `0xfffffff009a9ad6c` | ✓ |

Slot 0 (vtable[0x0]) → `0xfffffff009abeeac` (destructor in MemDescRelay code
range) confirms the vtable owner inherits from MemDescRelay.

**Sel-10 dispatch chain** (trace of x7=structureInputSize from user to bound check):

```
sel-10 → dispatch[10] fn=0x9ac96e4
  x7 ← [x21+0x38] (IOExternalMethodArguments.structureInputSize, user-controlled)
  braa vtable[0x720] → 0x9a99da0
    x22 ← x7                          ; save structureInputSize
    ... optional vtable[0xb0] call ...
    bl 0x9a99924                       ; lookup/validate scalar indexes
    x7 ← x22                          ; restore structureInputSize
    braa vtable[0x9e8] → 0x9aad5ac    ; 'set_block_dcp'
      x21 ← x7                        ; structureInputSize in x21
      bl 0x9abf590                     ; heap alloc for output struct (fixed size)
      cmp w23, #9 → b.lo ok; else err  ; scalarInputCount-2 must be < 9
      cmp x21, #0x1000 → b.ls ok; else err  ; block_size must be ≤ 4096
      [safe copy: at most 0x1000 bytes into 0x106c-byte output object at obj+0x54]
```

**Result [O]**: sel-10 heap overflow hypothesis is **refuted**. `structureInputSize` is
bounded to ≤ 0x1000 before any data copy. The copy destination is an output object of
size `0x106c`; the write window `obj+0x54 .. obj+0x1054` fits within that object
(copy length ≤ 0x1000 ≤ 0x106c-0x54=0x1018). No out-of-bounds write is reachable
from selector 10.

The AppleCLCD2 sel-27 panic DoS remains the only confirmed exploitable finding in
this campaign.

## Reproduction

From the repository root:

```sh
venv/bin/python lab/kc/dcp_vtable_audit.py lab/kc/kernel-24A446.decompressed
```

