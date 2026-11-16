# IODARTClient GOT helpers — bind/rebase decode re-verified, cross-image correction (2026-11-16)

Supersedes the target-disasm half of `reports/iodart_got_helpers_24A446.md`.
Host-only. Deliverable of `.bees/briefs/1/got-resolve.md`.

## 0. Tool recreated

`lab/kc_got_resolve.py` (was missing from the tree) — resolves a chained-fixup
GOT slot, or a GOT-stub, to its target VA:

```sh
python3 -m py_compile lab/kc_got_resolve.py
python3 lab/kc_got_resolve.py 0xfffffff007ff5c60 0xfffffff007ff5de0 --kc <kc>
```

Rebase decode: `target = base + (qword & 0xffffffff)`; `high32` = auth
diversity/key. Stubs are `adrp x17,PG; add x17,x17,#off; ldr x16,[x17]; braa
x16,x17`.

## 1. The two edges — which image?

| Image | slot `0x7ff5c60` | slot `0x7ff5de0` |
|---|---|---|
| `kernel-24A446.decompressed` | **`0x0`** (no fixup) | **`0x0`** (no fixup) |
| `kernel.decompressed` (27.2, xnu-13432.40.177.0.3~16) | `0x8011000003a8dba0` → `0xaa91ba0` | `0x80110000033c5c64` → `0xa3c9c64` |

So the prior report's edges (`0x994ab54 → 0x7ff5c60 → 0xaa91ba0`,
`0x994ae54 → 0x7ff5de0 → 0xa3c9c64`) are **27.2-image** results, even though the
report is titled "24A446". On 24A446 those GOT slots are unpopulated.

Stubs re-verified on 27.2: `0x994ab54: adrp x17,0x7ff5000; add x17,#0xc60; ldr
x16,[x17]; braa x16,x17`; `0x994ae54: … #0xde0 …`. ✓

## 2. Correction — the prior report's target disasm is from the other image

The prior report disassembles `0xa3c9c64` as `lsr x0,x10,#0xe; bl
0xfffffff00a39608c; cmp w8,#0x16` and calls it a "page-size / pmap-class helper".
That instruction sequence is the **24A446** content at `0xa3c9c64`. On 27.2 the
same VA is entirely different code (§3). The prior report therefore mixed a
27.2 slot resolution with a 24A446 target disassembly.

## 3. What the two targets actually are on 27.2 [O]

**`0xaa91ba0` — a global-config getter/accessor** (not a NOP sled, not a landing
pad):

```
bti c
adrp x8, 0x7c7e000
cbz  x0, done
ldr  w9,  [x8, #0x600]
ldr  w10, [x10, #0x730]      ; x10 = 0x7c7e000
cmp  w9, #0
csel w9, wzr, w10, eq
str  w9, [x0]                ; *arg = (*0x7c7e600==0 ? 0 : *0x7c7e730)
done:
ldr  w0, [x8, #0x600]
ret
```

A pure read of two boot globals (`0x7c7e600` / `0x7c7e730`) with an optional
store of one of them to the caller's pointer.

**`0xa3c9c64` — a bounded string-copy (`strlcpy`-style) helper:**

```
pacibsp … mov x20,x0; mov x21,x1; mov x22,x2
mov  x0, x1
bl   0xa239550              ; strlen
add  x2, x0, #1
cmp  x2, x22
b.hs  …                     ; if len+1 >= cap → copy cap-1
bl   0xaae0ad0              ; copy(dst, src[, n])
```

Callee `0xa239550` = a **SIMD `strlen`** (`uminv b1,v0.16b; fmov w2,s1; cbnz`
zero-scan loop); fingerprint-identical to 24A446 `0xa1f5550` (the str/copy-family
cluster). `0xaae0ad0` is the copy worker.

**Neither is IODART/TLBI/retype-specific.** Scan of the read windows: `tlbi = 0`,
`dsb/dmb = 0`, `sys = 0` for both targets and the `strlen` callee.

## 4. Symbolication [O negative]

Human-readable names remain **unavailable**: both targets fall in sparse regions
of the 24A446 map (nearest-symbol artifacts: `__mac_get_mount+0x56388`,
`is_iokit_server_routine+0x5274c`), and no exact cross-build byte match to a
named 24A446 symbol exists (the build differs). No name inferred.

## 5. Grade

| Claim | Label |
|---|---|
| Tool recreated, both edges resolve on 27.2 | [O] |
| Edges do **not** exist on 24A446 (slots zero) — prior report is 27.2-derived | [O] |
| Prior report's `0xa3c9c64` disasm is the 24A446 content (cross-image mix) | [O] |
| 27.2 targets = config getter + bounded string-copy; no TLBI/retype | [O] |
| Human-readable symbol names | open [I] (unobtainable from current map) |

Net: the two IODARTClient GOT helpers are **shared kernel helpers (config
accessor + bounded copy)**, unrelated to DART retype/drain — consistent with,
and reinforcing, the §G9 promotion (STATUS §362).
