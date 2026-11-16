# Workstream A lead (3) resolved — the IOAccessoryManager "runtime-indexed method table" is a tool artifact

Host-only static resolution. No device, no primitive claim. Companion to
`results/wsA_indirect_paths.md` §A (the §163 deep-dive) and `STATUS.md` §163/§358.

## 0. The lead

`STATUS.md` §163 ranked the top Workstream-A paths and, in deep-dive **A**, described:

> **IOAccessoryManager `0xfffffff0098bd7f8`** (`blraa x8,x16`): caller
> `0xfffffff0098bd6c0`, EXT-reachable depth 5. Table `0xfffffff007fccd30`, **282
> entries / 256 targets**; index is a **3-load object field chain**
> `lsl(ld(ld(ld(this+0x28)+0)+0xe0)), #3)` — a runtime value, not the call
> argument. … **This is a genuine run-time-indexed dispatch** … Follow-up: the
> writer of the `…+0xe0` field and whether an accessory/user-client message
> populates it.

This file answers that follow-up. **The characterization does not match the code
at the cited address.** The `0x98bd7f8` dispatch is an ordinary fixed-offset
virtual/member call; the `+0xe0` chain and the "282-entry table" belong to
different, also-fixed constructs in the same function; and a direct scan of the
whole kext `__text` finds **no** register-indexed-dispatch pattern. Lead (3) is
**discounted as a tool artifact**.

## 1. Kext attribution (corrects the mis-sized region label)

Flat image: `fileoff = VA − 0xfffffff007004000`. The site's fileoff is
`0x28b96c0`, inside the `com.apple.iokit.IOAccessoryManager` **`__text`**
segment `fileoff 0x27dd230..0x28c4e90` → VA `0xfffffff0097e1230..0xfffffff0098c8e90`.
(The generic `kext_regions()` walk mis-labels this span — it reported
`com.apple.driver.AppleAVE2`; the flat offset is authoritative, per §163's note.)

The nearest preceding symbol to `0x98bd6c0` is
`____ZN6IOPort19_addTransportToDictEP20IOPortTransportState_block_invoke`
at `0x98bcff8` — i.e. the code sits in the **`IOPort`** cluster. `0x98bd6c0`
itself opens with `bti c; pacibsp`, so it is a distinct (unlabeled) function.

## 2. What is actually at `0x98bd7f8`

Full function `0x98bd6c0` (the two indirect calls boxed):

```
0x98bd6dc: ldr   x19, [x0, #0x28]          ; x19 = this->m_0x28
0x98bd6e0: ldr   w8,  [x19, #0x18c]
0x98bd6e4: ldr   w2,  [x0,  #0x30]
0x98bd6e8: cmp   w8,  w2
0x98bd6ec: b.ne  #0x98bd704
0x98bd6f0: ...                             ; (early-out path)
0x98bd704: str   w2,  [x19, #0x18c]
0x98bd708: ldr   x16, [x19]                ; x16 = *x19   (vtable-ish ptr)
0x98bd70c: mov   x21, x19
0x98bd710: movk  x21, #0xcda1, lsl #48
0x98bd714: mov   x17, x19
0x98bd718: movk  x17, #0xcda1, lsl #48
0x98bd71c: autda x16, x17                  ; authenticate (mod 0xcda1)
0x98bd720: ldr   x8,  [x16, #0xe0]!        ; x8 = [vtbl + 0xe0]   <<< FIXED slot
0x98bd724: adrp  x1,  #0xfffffff0077fe000
0x98bd728: add   x1,  x1, #0x76c
0x98bd72c: mov   x0,  x19
0x98bd730: mov   w3,  #0x20
0x98bd734: movk  x16, #0x13f6, lsl #48
0x98bd738: blraa x8,  x16                  ; call vtbl[+0xe0]
0x98bd73c: ldr   w8,  [x19, #0x18c]
0x98bd740: cmp   w8,  #3
0x98bd744: b.hi  #0x98bd770
0x98bd748: adrp  x9,  #0xfffffff007fcc000
0x98bd74c: add   x9,  x9, #0xcf0          ; base 0x7fcccf0
0x98bd750: lsl   x8,  x8, #3
0x98bd754: cmp   x8,  w8, sxtw
0x98bd758: add   x10, x9, w8, sxtw
0x98bd75c: add   x16, x9, x8
0x98bd760: movk  x16, #0x2bad, lsl #48
0x98bd764: csel  x10, x10, x16, eq
0x98bd768: ldr   x2,  [x10]               ; x2 = relptr[ w8 ]  (arg, not a target)
0x98bd76c: b     #0x98bd778
0x98bd770: adrp  x2,  #0xfffffff0077f4000
0x98bd774: add   x2,  x2, #0x533
0x98bd778: bl    #0xfffffff009812ccc      ; IOPortTransportState::IOPortTransportState
...
0x98bd7d4: adrp  x1,  #0xfffffff007fcc000
0x98bd7d8: add   x1,  x1, #0xb58          ; x1 = 0x7fccb58 (const)
0x98bd7dc: bl    #0xfffffff0098c9120
0x98bd7e0: bl    #0xfffffff0097eb7bc
0x98bd7e4: movk  x17, #0xcda1, lsl #48
0x98bd7e8: autda x16, x17                  ; x16 authenticated (mod 0xcda1)
0x98bd7ec: ldr   x8,  [x16, #0x28]!        ; x8 = [x16 + 0x28]   <<< FIXED slot
0x98bd7f0: mov   x0,  x19
0x98bd7f4: movk  x16, #0x3a87, lsl #48
0x98bd7f8: blraa x8,  x16                  ; <-- the cited "site"
```

The cited site is fed by **`ldr x8,[x16,#0x28]!`** — a **constant +0x28**
authenticated vtable/member slot. It is *not* `+0xe0`, and it is *not*
indexed by any register.

The `…+0xe0` chain that §163 quoted as "the index" is the **other** indirect
call in the same function, `0x98bd738`, also a **fixed** slot
(`ldr x8,[x16,#0xe0]!`). Both `blraa` sites are ordinary virtual calls through
compile-time-constant vtable offsets — the canonical `instance_vtable` shape
(`[obj]→vptr→[vptr+off]`), not `indexed_table`.

## 3. The "282-entry table" `0xfffffff007fccd30` is a C++ vtable

`.symbols.plus.json` names `0xfffffff007fccd30` = **`vtable for IOAccessoryDock9Pin`**.
Its entries are PAC-signed method pointers (`0x80113771028bb7a8`, …), i.e. a
class vtable, not a dispatch table keyed by a runtime selector. The row key
`indexed_table:0xfffffff007fccdc0` is just `vtable + 0x90` (slot 18) — an
arbitrary interior offset of the same vtable.

The only **runtime-indexed** table touched by this function is at
`0xfffffff007fcccf0` (0x40 B before the vtable): 4 entries of signed
*relative* pointers (`0x00100000007f058b`, …), guarded by
`0x98bd740: cmp w8,#3; b.hi`, and loaded into **`x2` (a call argument)**, never
into a branch register. It is bounded and inert.

## 4. Whole-`__text` sweep: no genuine runtime-indexed dispatch

Scanning all **237,336** instructions of `com.apple.iokit.IOAccessoryManager`
`__text` (`0x97e1230..0x98c8e90`) for a register-indexed load feeding an
indirect branch:

* register-offset load (`ldr Xd,[Xn,Xm…]`) → `blraa/blr/braa/br` on `Xd`: **0 sites**;
* taint-propagated scan (indexed load **or** `add base,base,idx` → any tainted
  register used as an indirect-branch target): **0 sites**.

There is no runtime-indexed indirect dispatch anywhere in this kext.

## 5. Limitation recorded

The wsA `dynamic_index`/`indexed_table` classifiers conflated **constant**
vtable-slot loads (`[vptr+off]`) with **register**-indexed table loads in this
kext. Consequences for the §163 ranked list:

* The `dynamic_index` bucket is over-broad (8,929 sites; 2,247 attributed to
  IOAccessoryManager alone) and cannot be trusted row-by-row without the direct
  re-check performed here.
* Kext `instance_vtable`/`indexed_table` rows are **suspect** until re-verified
  against the actual code; the reliable route is
  `lab/kc/vslot_callers.py` / the `vtable for X` symbol map (5,940 classes), not
  the raw table heuristic.
* The core-kernel rows remain independently corroborated (lead 2 was resolved
  from raw disassembly in `results/wsA_lead2_linedisc_2026-11-16.md`).

## 6. Verdict

**Discounted (tool artifact).** `0x98bd7f8` is a fixed `+0x28` authenticated
virtual call; the `+0xe0` chain is the sibling fixed slot at `0x98bd738`; the
"282-entry indexed table" is the `IOAccessoryDock9Pin` vtable; and the kext
`__text` contains no register-indexed indirect dispatch. Lead (3) is not a
Workstream-A path. No uid-0, no kernel read/write primitive; standing gate
unchanged (`target proof: CLOSED`, kread `NONE`, kwrite `NONE`, uid 501).
