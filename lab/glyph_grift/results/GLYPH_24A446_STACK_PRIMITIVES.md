# CVE-2026-86950 on iOS 27.0.1 / 24A446 — patch state and stack primitives

Target: iPhone SE (3rd gen) / iPhone14,6 (A15), iOS 27.0.1, build 24A446.
Images: CoreGraphics extracted from the 24A446 dyld shared cache.
Evidence marks: **[O]** observed in the binary/tooling, **[I]** inferred,
**[U]** unresolved without on-device execution.

## 1. Patch state — 24A446 is vulnerable [O]

The 26.7.1 fix adds a clamp to `aa_double_to_fixed` before the int32 cast,
materialising `+/-1073737729.0` (`0x3FFFF001`). Byte-scanning the mapped
`__TEXT` for that FP64 constant:

| Build | `+1073737729.0` | `-1073737729.0` | Verdict |
|---|---|---|---|
| 24A446 (27.0.1) | 0 hits | 0 hits | **vulnerable** |
| 24B156 (27.2.1) | 1 hit | 1 hit | patched |

Disassembly agrees. In 24A446 `aa_moveto` ends in a bare conversion:

```
0x183c4e588  ldr   d2, [x19, #0xa8]     ; 0.5
0x183c4e58c  ldp   d3, d4, [x19, #0x88] ; 4096.0, 4096.0
0x183c4e590  fmadd d0, d3, d0, d2       ; 0.5 + 4096*dx
0x183c4e5a0  fcvtzs w9, d0              ; saturate to int32
0x183c4e5b0  stp   w9, w10, [x19, #0x20]
```

and `aa_lineto` converts through 64 bits and truncates:

```
0x183c4e85c  fmla   v0.2d, v17.2d, v1.2d
0x183c4e860  fcvtzs v0.2d, v0.2d
0x183c4e864  xtn    v0.2s, v0.2d        ; wrap, not saturate
```

So the differential the advisory describes — saturated moveto vs wrapped lineto
— is present in 27.0.1. It is *not* present in 27.2.1: no wrapping conversion
site exists there at all, because once the value is clamped to int32 range the
compiler can use the 32-bit convert on both paths. [O]

Reaching the conversion requires `ctx->flags & 0x30000 == 0`, which the binary
tests explicitly (`tst w8, #0x30000; b.eq <fast path>`); the clamping branch
below is the `ripr_Acquire` configuration. [O]

## 2. Allocation gate [O]

`aa_edgepool_state_t::cache_render` (24A446 @ `0x183fe5644`):

```
0x183fe56f8  sub  w8, w8, w28        ; width_px
0x183fe56fc  add  w21, w8, #0x10      ; width_px + 16
0x183fe5704  cmp  w8, #0x3f7          ; 1015
0x183fe5708  b.gt <heap path>         ; malloc(4*(w+16))
0x183fe570c  sbfiz x1, x21, #2        ; 4*(w+16)
0x183fe5714  and  x8, x8, #~0xf       ; round to 16
0x183fe5728  blraa x16, x17           ; __chkstk
0x183fe5730  sub  x24, x9, x8
0x183fe5734  mov  sp, x24             ; alloca
```

A second buffer (the row-pointer array, `8*(rows+16)`) has the same gate at
`0x183fe5774` and is carved *below* the coverage buffer. [O]

## 3. Frame map — distance from the coverage buffer end [O]

`cache_render` prologue: `stp x28,x27,[sp,#-0x60]!` … `sub sp, sp, #0x50`; the
dynamic alloca is carved under that. So the coverage buffer ends exactly
`locals_size` above the frame base:

| Offset from buffer end | Contents | PAC |
|---|---|---|
| +0x00 … +0x47 | locals (0x50 bytes) | — |
| +0x18 | row-array pointer (`[x29,#-0x38]`) | no |
| +0x40 | **current destination row pointer** (`[x29,#-0x10]`) | no |
| +0x48 | stack canary (`[x29,#-0x08]`) | — |
| +0x50 | saved x28, x27 | no |
| +0x60 | saved x26, x25 | no |
| +0x70 | saved x24, x23 | no |
| +0x80 | saved x22, x21 | no |
| +0x90 | saved x20, x19 | no |
| +0xa0 | saved x29, **x30** | **yes (pacibsp/retab)** |

The same structure appears in all four render variants
(`locals_size` 0xb0 / 0x90 / 0x50 / 0x50), in both 24A446 and 24B156, at
different image bases — computed from each function's own prologue by
`aa_locate.py`, never hardcoded. [O]

## 4. What the 16-bit increment can reach

The primitive is `ldrh wN,[xM,#2]!` / `strh wN,[xM]` — a per-edge 16-bit
read-modify-write walking upward, not a dense memset. [O]

* **Return address (+0xa0):** PAC-signed with SP as modifier (`pacibsp` at
  entry, `retab` at exit). Any 16-bit change breaks authentication, so this
  path ends in a fault, not control flow. PAC is doing its job here. [O]
* **Saved callee-saved registers (+0x50…+0x9f):** unsigned data pointers.
  They are restored at the epilogue, so a bump survives into the caller. To
  reach them the walk must cross the canary at +0x48 — 8 bytes. Because the
  writes are edge-driven, a contour that places edges either side of the
  canary could skip it in principle, but whether the writer can be steered that
  precisely is **[U]** without on-device execution.
* **Locals below the canary (+0x00…+0x47):** reachable *without* touching the
  canary. The valuable one is +0x40, the destination row pointer, reloaded per
  row and used by the row emitter (`strb w20,[x16],#1`). Bumping it turns the
  bounded 16-bit add into a shifted row write — a data-only pivot that PAC does
  not cover, because these are plain data pointers. [O for the layout, I for
  exploitability]

Net: on A15 there is no MTE, so nothing tags this memory and the only active
mitigation on the path is PAC on the return address plus the stack canary. The
useful primitive is therefore **data-only** — a 16-bit bump of a live pointer in
the renderer's own frame — exactly the composition the advisory hints at, and
not a control-flow hijack.

## 5. MTE

iPhone14,6 is A15, which does not implement FEAT_MTE, so tag-check faults
cannot occur regardless of allocation path. All MTE reasoning from the host
macOS lab (M5, `FEAT_MTE=1`) is inapplicable to this target. [O for the SoC
constraint, per operator]

## 6. Toolchain note (affects any harness built locally)

`clang -arch arm64e -mbranch-protection=pac-ret` on this host emits a prologue
of `paciasp; pacibsp` but an epilogue of `autiasp; retab`, i.e. the pointer is
B-key signed and A-key authenticated. Every such binary bus-errors at the first
function return, including a two-line `main`. Apple's own binaries use
`pacibsp`/`autibsp`, so this is a local codegen defect, not intended ABI. [O]

Consequence: the earlier lab note that the hardened rebuild "crashes
identically → MTE/PAC do not stop the vulnerable path" was measuring this
artifact, not the CVE. Plain `-arch arm64e` (no `-mbranch-protection` flag)
still produces `pacibsp` / `retab` and runs correctly — use that for harnesses.

## 7. Reproduction

```sh
lab/glyph_grift/aa_locate.py <CoreGraphics from dsc>
```

Exit 0 = vulnerable, 1 = patched. No symbols, no addresses: candidates are
found by instruction encoding and classified by dataflow on the converted
register, and the frame map is derived from the prologue.

Pitfalls hit while building this:

- `dyld_shared_cache_arm64e.symbols` is a packed **binary** table, not text.
  `grep`/`nm` on it give nothing usable; extract the dylib with
  `ipsw dyld extract <dsc> <name> -o out --stubs` and run `nm` on that Mach-O.
- `ipsw dyld disass --vaddr X` starts from the *function* head, not X. To read a
  mid-function block, disassemble the vmaddr range directly (capstone), using
  the `__TEXT` vmaddr/fileoff from the Mach-O to translate.
- Capstone's `disasm()` stops at the first undecodable word, so a whole-section
  sweep silently returns nothing. Scan encodings first, then decode windows.
