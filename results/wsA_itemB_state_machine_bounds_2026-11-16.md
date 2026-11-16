# wsA item B — `this+0xb8` table dispatch is a bounds-checked state machine (NEGATIVE)

Host-only static analysis. No device run; no primitive claim. Standing gate
unchanged: `target proof: CLOSED`, kread `NONE`, kwrite `NONE`, uid 501.

**Verdict up front.** The lead recorded in `results/wsA_indirect_paths.md` §B —
a 64-byte-stride function-pointer table at `0xfffffff00ad43f48` indexed by a
**signed 32-bit** selector read from `this+0xb8`, dispatched with
`ldr x8,[x10,#0x28]; blraa x8,x17` at `0xa79daf4` — asked one open question:
*is the selector bounds-checked before the table walk?* **Yes.** The selector is
committed only through a `cmp w21,#7; b.ls` gate, and the table has exactly
8 valid records. This resolves the lead **negative**, not as a primitive.

This is the same bounded-array conclusion reached for the method-side (§3) and
trap-side (§7) `idxbase` rows, now confirmed on the wsA item-B dispatch.

## 1. The dispatcher

The table walk lives in the function whose prologue is `0xfffffff00a79d3d8`
(`pacibsp; sub sp,sp,#0x110; … mov x20,x2; mov x19,x0`). The nearest symbol
(`work_interval_ctl+0x3814`) is a stale/aliased name — the symbol table is
misaligned in this range — so the text below cites addresses, not names.
`x19 = this` (arg0), `x20 = x2` (the third argument).

The function is reached only indirectly: a scan of every `bl`/`b` in the
image's `__text`/`__text_exec` finds **0 direct callers** of `0xa79d3d8`
(consistent with the wsA depth-1 xref from `accept_nocancel`).

## 2. The selector is gated to `[0,7]`

The **new** state is loaded from `*(x2)` and bounded before any table access:

```
0xfffffff00a79df18  ldr   w21, [x20]          ; w21 = NEW = *(x2)
0xfffffff00a79df1c  cmp   w21, #7            ; <-- BOUND (unsigned)
0xfffffff00a79df20  b.ls  #0xfffffff00a79e094 ; [0..7] -> table walk
0xfffffff00a79df24  mov   w0, #6             ; else: error, NO table access
0xfffffff00a79df28  b     #0xfffffff00a79e4b0
```

`b.ls` is an *unsigned* lower-or-same test, so a negative or >7 value takes the
error path (`w0 = 6`) and never reaches the table.

## 3. The commit block

The only branch into the state-machine block `0xa79e094` is that gate; its
fallthrough predecessor is `0xfffffff00a79e090 b #0xfffffff00a79e5f8`
(no fallthrough), so the block is entered **only** through `cmp #7`:

```
0xfffffff00a79e094  ldrsw x8, [x19, #0xb8]    ; x8 = CUR  (committed state)
0xfffffff00a79e098  cmp   w21, w8            ; NEW == CUR ?
0xfffffff00a79e09c  b.eq  #0xfffffff00a79e4ac
0xfffffff00a79e0a0  ldr   w20, [x19, #0xbc]
0xfffffff00a79e0a4  adrp  x22, #0xfffffff00ad43000
0xfffffff00a79e0a8  add   x22, x22, #0xf48
0xfffffff00a79e0ac  add   x9, x22, x8, lsl #6  ; table[CUR]
0xfffffff00a79e0b0  eor   x16, x22, x9
0xfffffff00a79e0b4  tst   x16, #-0x40000000000000   ; PAC range guard (NOT a bound)
0xfffffff00a79e0b8  b.eq  #0xfffffff00a79e0c0
0xfffffff00a79e0bc  movk  x9, #0xc8a2, lsl #48
0xfffffff00a79e0c0  ldr   x8, [x9, #8]         ; table[CUR].fn@8
0xfffffff00a79e0d0  blraa x8, x17            ; call table[CUR].fn@8(this,x3)
0xfffffff00a79e0d4  lsl   x8, x21, #6         ; NEW still in w21 (callee-saved)
0xfffffff00a79e0d8  ldr   x8, [x22, x8]        ; table[NEW].fn@0
0xfffffff00a79e0e8  blraa x8, x17            ; call table[NEW].fn@0(x20,this)
0xfffffff00a79e0ec  cbz   w0, #0xfffffff00a79e594
0xfffffff00a79e594  str   w21, [x19, #0xb8]   ; commit NEW as the current state
```

`w21` (NEW, already `[0,7]`) is preserved across the `blraa` at `0xa79e0d0`
(`x21` is callee-saved and the code relies on that), so the value committed at
`0xa79e594` is the gated one.

Note the `eor/tst … movk #0xc8a2` at `0xa79e0b0…bc` is the PAC pointer-range
guard, **not** a bounds check — the bound is the `cmp #7` in §2.

## 4. Writers of `+0xb8` and table extent

- Within the dispatcher (`0xa79d3d8`), the **only** writer of `[x19,#0xb8]` is
  the gated `str w21` at `0xa79e594`. The other reads (`0xa79da98` `ldr w8`,
  `0xa79daf4` `ldrsw x8`, `0xa79e094` `ldrsw x8`, `0xa79e0f0` `ldrsw x8`) all
  consume CUR, i.e. the committed value.
- The predecessor prologue `0xa79cdb0` initializes the field to 0
  (`0xa79cee0 str wzr,[x19,#0xb8]`).
- Table `0xfffffff00ad43f48` (in `com.apple.kernel/__data`): records `[0]…[7]`
  all carry valid `com.apple.kernel/__text` chained-fixup pointers at `+0x00` and
  `+0x28`; record `[8].+0x00 = 0x64` is **not** a pointer — consistent with an
  8-state table behind the `cmp #7` bound.

So CUR — read with `ldrsw` at the wsA-cited site — is confined to `[0,7]` by
construction, and the wsA question (an unbounded signed index) is answered **no**.

## 5. Relationship to T-INPUT-BASE

The NEW value derives from `*(x2)` (a function argument), i.e. it *can* be
influenced by the caller. What makes it safe is the explicit gate, not an
absence of user input. This is exactly the bounded-array (`L_OFF`) class that
`lab/kc/input_base_deref.py` flags as informational: object base + user index,
with the index range-checked before use. It does not add a `T-INPUT-BASE`
strong flag.

## 6. Limitation

A whole-image census of writers to the *generic* offset `+0xb8` is not
meaningful — the offset is shared by unrelated structures. The decisive evidence
is the in-function write set (§4) plus the gate (§2). (Tooling note: linear
`md.disasm` over the full 9 MB core `__text` desyncs on embedded data and misses
individual instructions; every instruction cited here was decoded at its exact
file offset, which is desync-free.)

## 7. Reproduce

Decode at the cited file offsets (`fileoff = VA − 0xfffffff007004000` for core):
`0xa79df18` (gate), `0xa79e094`/`0xa79e594` (block/commit), `0xa79daf4`
(wsA site), `0xa79cee0` (init). Table at `0xfffffff00ad43f48`, 64-byte stride.
