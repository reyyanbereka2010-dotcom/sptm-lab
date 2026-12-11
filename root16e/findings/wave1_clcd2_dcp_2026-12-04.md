/**
 * [INPUT]: flat target `lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5`
 *          (build 23E254, iOS 26.4.1, iPhone17,5 / t8140 / arm64e); `lab/kc/kext_func_diff._regions`
 *          region map; `lab/arm64_sweep.disasm_all` + capstone; device service census
 *          `root16e/findings/data/dev_svcscan_all.txt` (AppleCLCD2 openable on types 0-7);
 *          prior `results/clcd_sel6_and_imf_sel5_provider_bound_2026-11-10.md` (24A446 sel6
 *          shape) and `results/dcp_vtable_audit_2026-11-09.md` (delegated-vtable method).
 * [OUTPUT]: the AppleCLCD2 / IOMobileGraphicsFamily external-method surface on 23E254:
 *           the in-kext dispatcher VA, the 0x18-stride dispatch table VA, every slot
 *           0..0x5c with its scaIn/strIn/strOut/scaOut counts, the selector-6 handler
 *           end-to-end, the scalar-to-callee-pointer candidates, and the uid-501
 *           reachability statement.
 * [POS]: host-only static wave-1 enumeration. Resolves the AppleCLCD2/DCP "custom
 *        dispatcher" left open by `findings/app_openable_uc_copy_audit_2026-12-03.md`
 *        row 19. Does NOT re-audit the shared 2022 dispatcher and does NOT touch the
 *        device. Every VA is a static VA in the flat kernelcache (KASLR-slide-relative).
 */

# AppleCLCD2 / IOMobileGraphicsFamily external-method surface — `23E254`

Target: `kernelcache.release.iPhone17,5`, build `23E254` (iOS 26.4.1), iPhone17,5 /
t8140 / arm64e. Host-only static disassembly; no trigger sent. Facts observed in this
build are tagged **[O]**; unproven follow-ups are **[H]**.

---

## 1. The dispatcher and the table (both found)

The AppleCLCD2 external-method override is an in-kext function in
`com.apple.iokit.IOMobileGraphicsFamily` `__text`:

```
externalMethod override   0xfffffff009d53a44   (__text)
referenced by method table 0xfffffff008135808   (IMF __const, fixup tag 0x8011b352)
dispatch table base        0xfffffff0081359b8   (IMF __const)
entry stride               0x18
selector bound             cmp w1,#0x5c ; b.ls      -> valid selectors 0..0x5c
```

The stride is fixed by the dispatcher's own index math **[O]**:

```
0x9d53a5c  cmp  w1, #0x5c
0x9d53a60  b.ls #0x9d53a6c                 ; selector > 0x5c -> 0xe0000001-family error
...
0x9d53a78  ldr  x0, [x0, #0xd8]            ; x0 = sub-object (delegated provider)
...  autda ; ldr x8,[x16+0x5b8] ; blraa     ; FIRST: [self+0xd8]->vtable+0x5b8 permission gate
0x9d53aa0  cbnz w0, #error                 ; gate nonzero -> refuse
0x9d53acc  mov  w8, #0x18
0x9d53ad0  umull x8, w21, w8               ; x8 = selector * 0x18   <-- STRIDE
0x9d53ad4  adrp x9, #0x8135000
0x9d53ad8  add  x9, x9, #0x9b8             ; x9 = 0xfffffff0081359b8  <-- TABLE BASE
0x9d53ae0  add  x3, x9, w8, sxtw           ; x3 = &table[selector]  (overflow -> PAC-poison csel)
...
0x9d53afc  mov  x4, x19                    ; handler args: (target, sel, args, &entry, target, 0)
0x9d53b2c  braa x17, x16                   ; x17 = [*(0x8134800)+0x550]
```

`*(0xfffffff008134800)` decodes (chained rebase, low32 = VA-KB) to
`0xfffffff007cf3320` (`com.apple.kernel` `__const`); its `+0x550` word resolves to the
shared kernel invoker `0xfffffff00ae1f3d0`. So the CLCD2 dispatcher performs the
permission gate and the table lookup, then hands the resolved entry to the generic
`IOExternalMethod` invoker, which enforces the per-selector counts before calling the
handler. Selector 0x44, 0x4e, 0x4f, 0x55 take special caching branches (`0x9d53b30`,
`0x9d53b40`) into the same table **[O]**.

Cross-check of the table decode: slot 6 lives at `0xfffffff008135a48`
(`0x81359b8 + 6*0x18`) and its chained word decodes to `0xfffffff009d540fc` **[O]**.

### 1.1 Entry format

```
+0x00 u64  handler VA        chained rebase tag 0x8030bcad, value = KB + low32
+0x08 u32  checkScalarInputCount
+0x0c u32  checkStructureInputSize
+0x10 u32  checkScalarOutputCount
+0x14 u32  checkStructureOutputSize
```

`0xffffffff` == "variable / unbounded" as in `IOExternalMethodDispatch`.

### 1.2 Build divergence (do not pair positionally)

The 24A446 sel-6 handler is `0xfffffff009ac92d8` under table `0xfffffff008032560` with a
**0x28** stride (`results/clcd_sel6_and_imf_sel5_provider_bound_2026-11-10.md`). Slot 6
decodes to the known handler only under 0x28, and the 24A446 IMF `__text` contains **no**
`umull …, #0x18` dispatcher. On 23E254 the format changed to a bespoke 0x18-stride table
plus the in-kext dispatcher above. A vanilla 0x28-stride positional pairing across these
two builds will mis-read the 23E254 table **[O]**.

---

## 2. Full slot enumeration (0..0x5c, 93 slots)

`DEFAULT` = shared "unsupported selector" body `0xfffffff009d557d4`
(`IOLog("... unsupported") ; return 0xe00002c7`). `NULL` = unpopulated slot
(word decodes to kernel base, zero handler). Counts in hex; omitted == 0.

```text
 idx  handler             scaIn strIn  strOut scaOut
  0   0xfffffff009d53e9c   3     -       -      -
  1   DEFAULT              -     -       -      -
  2   DEFAULT              -     -       -      -
  3   0xfffffff009d53ee4   2     -       1      -
  4   0xfffffff009d54038   -     -       1      -
  5   0xfffffff009d54078   -   0x588     -      -
  6   0xfffffff009d540fc   3     -       -      -        <-- flagged
  7   0xfffffff009d542c4   -     -       1      -
  8   0xfffffff009d5431c   -     -       2      -
  9   DEFAULT              2     -       -      -
 10   0xfffffff009d54894   1     -       -      -
 11   0xfffffff009d548d4   2     -       -      -
 12   0xfffffff009d54918   1     -       -      -
 13   0xfffffff009d54928   1     -       -      -
 14   0xfffffff009d549a0   2     -       1      -
 15   0xfffffff009d54a10   2     -       1      -
 16   0xfffffff009d54a80   1     -       -      -
 17   0xfffffff009d54ac0   -   0xc0c     -      -
 18   0xfffffff009d54b14   -     -       1      -
 19   0xfffffff009d54b6c   1     -       -      -
 20   0xfffffff009d54c94   2     -       -      -
 21   DEFAULT              2     -       -      -
 22   0xfffffff009d54cd8   1     -       -      -
 23   0xfffffff009d54d18   2     -       -      -
 24   0xfffffff009d54da0   -     -       -     0x10
 25   0xfffffff009d54ddc   -     -       1      -
 26   0xfffffff009d54e1c   -     -       -      -
 27   0xfffffff009d54e5c   -     -       -     0xc0c
 28   0xfffffff009d54f5c   -     -       1      -
 29   0xfffffff009d55028   -     -       -     0x8
 30   0xfffffff009d55064   1     -       -      -
 31   0xfffffff009d550a4   1     -       -      -
 32   DEFAULT              2     -       -      -
 33   0xfffffff009d55204   1     -       -      -
 34   0xfffffff009d55244   1     -       -      -
 35   0xfffffff009d55284   1     -       -      -
 36   DEFAULT              -     -       -      -
 37   DEFAULT              -     -       -      -
 38   DEFAULT              -     -       -      -
 39   DEFAULT              -     -       -      -
 40   DEFAULT              -     -       -      -
 41   0xfffffff009d552c4   1     -       -      -
 42   0xfffffff009d5530c   -     -       -     0x14
 43   0xfffffff009d55360   -     0x4     -      -
 44   0xfffffff009d553b4   -    0x10     -      -
 45   DEFAULT              -     -       -      -
 46   DEFAULT              -     -       -      -
 47   0xfffffff009d55408   4     -       -      -
 48   0xfffffff009d55474   2     -       1      -
 49   0xfffffff009d55558   1     -       1      -
 50   0xfffffff009d54c54   2     -       -      -
 51   0xfffffff009d54bac   1     -       -      -
 52   0xfffffff009d54178   1     -       -      -        <-- flagged (see 5)
 53   0xfffffff009d54388   2     -       -      -
 54   0xfffffff009d54f18   1     -       -     0x48
 55   0xfffffff009d54e98   1   0x48     -      -
 56   0xfffffff009d543cc   -   0x9c     -      -
 57   0xfffffff009d54bec   -     -       1      -
 58   DEFAULT              2     -       -      -
 59-65 NULL
 66   0xfffffff009d54448   2     -       -      -
 67   0xfffffff009d54488   -     -       1      -
 68   0xfffffff009d5479c   1   0x100     -      -
 69   0xfffffff009d555c8   -   0x88     -      -
 70-71 NULL
 72   0xfffffff009d550e4   4     -       -      -
 73   0xfffffff009d550fc   2     -       -      -
 74   0xfffffff009d55178   1     -       2     0x40
 75   0xfffffff009d55630   -   0x8008    -      -
 76   DEFAULT              -     -       -      -
 77   0xfffffff009d55640   -     -       1      -
 78   0xfffffff009d544f0   -     -       -      -
 79   0xfffffff009d545e4   -     -       -      -
 80   0xfffffff009d55690   -     -       1      -
 81   0xfffffff009d541b8   2     -       -      -        <-- flagged (see 5)
 82   0xfffffff009d554f0   -     -       1      -
 83   0xfffffff009d53f70   1     -       1      -
 84   0xfffffff009d54edc   -     0x4     -      -
 85   0xfffffff009d54664   -     -       -      -
 86   0xfffffff009d546e4   -   0xffffffff -     1     <-- VAR (self-enforced)
 87   0xfffffff009d5578c   1     -       -      -
 88   0xfffffff009d556e4   1     -       -      -
 89   0xfffffff009d54d5c   1     -       -      -
 90   0xfffffff009d54fc0   -     -       1      -
 91   0xfffffff009d541fc   -     -       1      -
 92   0xfffffff009d54260   -     -       1      -
```

Structure-bearing selectors:

- `structureInput` fixed: **5** `0x588`, **17** `0xc0c`, **43** `0x4`, **44** `0x10`,
  **55** `0x48`, **56** `0x9c`, **68** `0x100`, **69** `0x88`, **75** `0x8008`,
  **84** `0x4`.
- `structureInput` variable: **86** `0xffffffff` (the handler itself enforces
  `ldr w8,[args+0x38]; cmp w8,#0x48`).
- `structureOutput` fixed: **24** `0x10`, **27** `0xc0c`, **29** `0x8`, **42** `0x14`,
  **54** `0x48`, **74** `0x40`.
- No slot declares both a structure input and a structure output.

---

## 3. Selector 6 — end-to-end

Table entry `0xfffffff008135a48` -> handler `0xfffffff009d540fc`
(`scaIn=3, strIn=0, strOut=0, scaOut=0`). Body (entry `+0x10` is the first real op):

```
0x9d540fc  pacibsp
0x9d5410c  mov  x19, x0
0x9d54110  ldr  x8, [x2, #0x20]     ; x8  = args->scalarInput
0x9d54114  ldr  w2, [x8]            ; s0
0x9d54118  ldr  w3, [x8, #8]        ; s1
0x9d5411c  ldr  w4, [x8, #0x10]     ; s2
0x9d54120  str  w2, [x0, #0xf8]     ; FIXED self-offset store of s0
0x9d54124  strb wzr, [x0, #0x100]
0x9d54128  ldr  x0, [x0, #0xd8]     ; x0 = delegated sub-object
... autda ... ; slot +0x588 ; braa   ; subobj->method_0x588(self, s0, s1, s2)
... if [self+0x100] bit0 set -> 0xe00002d6 else str wzr,[self+0xf8]
```

The only store is `s0 -> [self+0xf8]` (a **fixed** kernel offset on the client object);
the three scalars then flow as ordinary arguments into the sub-object virtual method at
`[self+0xd8]->vtable+0x588`. There is no structure input, no copy, no caller-chosen
address or length **[O]**. This matches the 24A446 shape
(`results/clcd_sel6_and_imf_sel5_provider_bound_2026-11-10.md`), which concluded the
type-0/type-4 return-code split is a power-state answer (`kIOReturnNoPower`), not a
memory-safety one. Selector 6 is **not** a primitive **[O]**.

---

## 4. Structure-copy / index check across all handlers

Every non-default handler was disassembled one function deep (stop at `ret`/`retab`) and
scanned for (a) a caller scalar used as a memory base, (b) a caller-controlled index into
an in-object array, (c) a direct bulk-copy call. Tool:
`root16e/findings/data/wave1_clcd2_dcp_2026-12-04.py` (table + call targets).

Direct `bl` targets across the whole surface reduce to:

- `0xfffffff009d52068` — the `[self+0xe8]`-keyed permission/context check (sel 5/68/83/86).
- `0xfffffff00ad80e30` — kernel log/`IOLog`-class helper (sel 47/48/53/56/87/88).
- `0xfffffff009d52544`, `0xfffffff009d52280`, `0xfffffff009d5310c`,
  `0xfffffff009d53868` — thin forwarded helpers on the input/return path.

**No handler calls a `memcpy`/`memmove`** and none performs a pointer-walked copy. Input
data is either loaded field-by-field (scalars) or forwarded wholesale (structure input
pointer) to a delegated sub-object virtual method; the delegated method owns any copy.

Indexed access: only **selector 73** (`0xfffffff009d550fc`, `scaIn=2`) indexes an
in-object array — `add x9,self,#0x110; mov w10,#0xb0; mul w10,w1,w10` with a hard
`cmp w1,#7 ; b.ls` guard, i.e. a 0..7 bound on `self+0x110 + idx*0xb0` **[O]**. No
caller-controlled index reaches an unbounded destination.

---

## 5. Scalar-to-pointer candidates (the only live question)

A precise per-function taint pass (scalars loaded from `args+0x20` tracked into every
memory base and indirect branch) produced **zero** in-body uses of a caller scalar as an
address. The scalar-to-callee cases where a caller scalar might be dereferenced by the
delegated method are:

- **Selector 81** (`0xfffffff009d541b8`, `scaIn=2`) — the strongest:
  ```
  0x9d541c0  ldp  x9, x8, [x8]        ; x9 = scalar[0], x8 = scalar[1]
  0x9d541c4  orr  x1, x8, x9, lsl #32 ; x1 = s1 | (s0 << 32)   <-- 64-bit from two u32
  ... autda ... ; slot +0x6e0 ; braa  ; subobj->method_0x6e0(x1)
  ```
  Two caller-supplied `u32` scalars are assembled into a **full 64-bit argument** and
  passed to sub-object vtable slot `+0x6e0`. If that method treats `x1` as a pointer, this
  is an arbitrary kernel-address argument (two-u32 pointer reconstruction). **[H]**
- **Selector 52** (`0xfffffff009d54178`, `scaIn=1`) drives the **same** slot `+0x6e0`
  with a single zero-extended 32-bit scalar (`ldr w1,[x8]`), i.e. a 32-bit variant of the
  same shape. **[H]**
- **Selector 47** (`0xfffffff009d55408`, `scaIn=4`) forwards `s0,s1` (64-bit) as `x0,x1`
  into helper `0xfffffff009d536d4` -> `0xfffffff00adf8af0`, which stages them as a
  16-byte stack buffer (`stp x0,x1,[sp]`) and passes `&buffer` to a global object's
  vfunc; they are consumed as **data**, not as an address **[H]-weak, no deref seen**.

The distinguishing fact — whether slot `+0x6e0` dereferences its argument — lives in the
concrete class of the instance cached at `[self+0xd8]`, which is built at open/start time
and is not resolvable from the static image **[H]**.

---

## 6. uid-501 reachability

- `AppleCLCD2` is openable by the sandboxed helper on **types `[0,1,2,3,4,5,6,7]`**
  (`root16e/findings/data/dev_svcscan_all.txt`, 2026-12-03 uid-501 census). **`[O]`**
  (device-derived), and AppleCLCD2 serves as its own node (no separate `*UserClient`
  string in the DCP kext).
- Path: `IOServiceOpen(AppleCLCD2, type)` -> `IOConnectCallMethod(selector<=0x5c,
  scalarIn, structIn, structOut)`. The dispatcher `0xfffffff009d53a44` runs the
  `[self+0xd8]->vtable+0x5b8` gate first, then the table lookup, then the shared kernel
  invoker `0xfffffff00ae1f3d0` enforces the counts and invokes the handler. The path is
  statically complete for selectors 0..0x5c. **`[O]` (static)**
- Not device-verified **in this pass** (host-only; no trigger sent). Recorded context: the
  2026-12-03 device selsweep hung at `AppleCLCD2` selector 6 (a live observation, out of
  scope here).

---

## 7. Negatives (explicit)

- No handler uses a caller scalar as a memory address in its own body (precise scan: 0
  hits across all 70 non-default handlers). **`[O]`**
- No handler performs an args-derived copy; no `memcpy`/`memmove` direct call on the
  surface. **`[O]`**
- No caller-controlled index into an in-object array except selector 73, bounded `0..7`.
  **`[O]`**
- The only variable-size `structureInput` is selector 86, and its handler self-enforces
  `structureInputSize == 0x48`. **`[O]`**
- Selector 6 is a fixed self-offset scalar store plus a delegated virtual call; not a
  primitive. **`[O]`**
- No new `0xffffffff` unbounded slot beyond selector 86 on this surface. **`[O]`**

---

## 8. One next step

Resolve the concrete class of the object cached at `[self+0xd8]` (from `AppleCLCD2`
`open()`/`start()` or a live instance) and disassemble its vtable slot `+0x6e0`. If that
method dereferences `x1` as a pointer, **selector 81 is a two-u32 arbitrary-kernel-address
argument** (`[H]` -> primitive); if it rejects or range-checks `x1`, close selectors 52/81
and the scalar-to-pointer question is negative on this surface.

---

## 9. Reproduction

```text
cd /path/to/sptm-lab
~/pwnenv/bin/python root16e/findings/data/wave1_clcd2_dcp_2026-12-04.py
# table 0xfffffff0081359b8  stride 0x18  slots 93
# dispatcher 0xfffffff009d53a44 ; method table 0xfffffff008135808
# sel6 0xfffffff009d540fc ; scalar-to-pointer candidates sel 81 / sel 52 (slot +0x6e0)
```

RUNG: NONE (below CRASH — static enumeration only; no fault, leak, write, or exec
primitive confirmed; selector 81 remains an unproven `[H]` candidate)
