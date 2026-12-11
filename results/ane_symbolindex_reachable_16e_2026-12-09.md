# ANE symbolIndex kernel write is app-REACHABLE on the 16e (iPhone17,5 / 24A446)

<!--
[INPUT]: lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5 (vulnerable),
         lab/kc/27.2.1/24B156__iPhone17,5/kernelcache.release.iPhone17,5 (fixed),
         com.apple.driver.AppleH16ANEInterface;
         method_table.py (IOExternalMethodDispatch2022 decode), funcstarts, va_disasm,
         forward BL/B function-call BFS (this receipt).
[OUTPUT]: this receipt; /tmp/ane16/{A_in_map.txt,B_in_map.txt} full function dumps.
[POS]: reverses results/ane_reach_walk_round2_2026-11-28.md for the T8140/H16 image.
       On 24A446 the symbolIndex table-index consumer is NOT dead: an app-openable
       user-client selector reaches it. This is the first app-reachable kernel-write
       entry localized on our exact device build.
-->

Date: 2026-12-09
Target: iPhone 16e, iPhone17,5, A18/T8140, iOS 27.0.1 `24A446`, uid 501.
Lead: CVE-2026-84494 / CVE-2026-112696 (ANE OOB write, "write/corrupt kernel
memory"), public pin iPhone17,5/24A435. All addresses below are re-localized on
**our** 16e pair, not quoted.

## 1. The site exists and is identical in shape to the A15 pair [O]

`com.apple.driver.AppleH16ANEInterface` on 24A446 (base_va `0xfffffff007445130`):

| function | entry | insns | symbolIndex load | storeback |
|---|---|---|---|---|
| `processInputBufferMappingInfo` | `0xfffffff008c2660c` | 358 | `ldr w22,[x10]` @ `0xfffffff008c266d4` | `str w22,[x12]` @ `0xfffffff008c26a54` |
| `processOutputBufferMappingInfo` | `0xfffffff008c26ba4` | 354 | (twin) | (twin) |

Vulnerable shaping (24A446):

```asm
0xfffffff008c266d4  ldr   w22, [x10]        ; symbolIndex (code-controlled field)
0xfffffff008c26718  cmp   w8, w22           ; EQUALITY with record field, not a bound
0xfffffff008c26798  ldr   x9, [x21, #0x20]  ; record-array base
0xfffffff008c2679c  lsl   x10, x22, #4      ; symbolIndex * 16
0xfffffff008c267a4  add   x12, x9, w10, sxtw
0xfffffff008c267b4  ldr   w9, [x12]         ; OOB read at [base + idx*16]
0xfffffff008c26a54  str   w22, [x12]        ; STOREBACK of the index through idx*16
```

`lsl x10,x22,#9` @ `0xfffffff008c26780` shapes a second OOB base from
`[x21,#0x40]` (stride 0x200). The `sxtw`/`csel`/`0x2bad` pairs are only the
address-overflow trap idiom, not a bounds check.

24B156 fixed twin `0xfffffff008ccb41c`:

```asm
0xfffffff008ccb4c0  ldr   w19, [x10]
0xfffffff008ccb4c4  ldr   w8, [x22, #0x48]  ; totInputBuffers
0xfffffff008ccb4c8  cmp   w19, w8
0xfffffff008ccb4cc  b.hs  #0xfffffff008ccb894  ; <<< gate Apple added
...
0xfffffff008ccb87c  str   w19, [x12]
```

Same defect, same fix, exact size delta 358→434 / 354→430 insns as the A15 pair.
The fix is real and present on the 16e.

## 2. The site is app-reachable on the 16e — NOT dead (the round-2 verdict reverses)

`results/ane_reach_walk_round2_2026-11-28.md` concluded the consumer is
"unreferenced" — but that was the **A15/H11** image, where the two mapping
functions had zero callers. On the 16e/H16 image each mapping function has
**2 callers**, all inside `0xfffffff008c23bd0`, and that function is reachable
from an app-openable user-client selector.

Forward `bl`/`b` function-call BFS (whole H16 `__text`, 3684 nodes) from
selector 2 (`0xfffffff008cbd920`) yields a concrete 7-hop path:

```
sel2 0x8cbd920 -> 0x8cb5578 -> 0x8c20d50 -> 0x8c212b0 -> 0x8c21ec0
     -> 0x8c234c4 -> 0x8c23bd0 -> 0x8c2660c   (processInputBufferMappingInfo)
sel5 0x8cbdde4 -> 0x8cb9318 -> 0x8c26148 -> 0x8c23bd0 -> 0x8c2660c / 0x8c26ba4
```

## 3. Which class and which selector — the app entry [O]

`method_table.py` decodes two 11-entry `IOExternalMethodDispatch2022` tables in
H16 `__DATA_CONST.__const`:

- `@0xfffffff007ff0148` (small structs) — dispatched by `0xfffffff008cbb994`
- `@0xfffffff007ff03c8` (big structs) — dispatched by `0xfffffff008cbbb98`

`0x8cbbb98`/`0x8cbb994` are genuine `externalMethod` implementations: they load
`x5=[x0+0x198]`, `x3=&table`, `w4=0x0b` (11) and call the IOUserClient dispatch
helper `0x8d65bd0`. The big-struct table `@0x7ff03c8` holds the chain roots:

```
sel 2  fn 0xfffffff008cbd920  scalarIn=1  structIn=3152 (0xc50)  async=1
sel 5  fn 0xfffffff008cbdde4  scalarIn=1  structIn=2088 (0x828)
```

Class ownership (dyld chained-fixup decode of the OSMetaClass static ctor
`0x8cbc8dc`):

| global | class name | metaclass vtable |
|---|---|---|
| `0xb8b43d8` | `ANEClientInterface` | `0x7fee650` |
| `0xb8b4428` | `H11ANEInDirectPathClient` | `0x7fef360` |
| `0xb8b4450` | `H1xANELoadBalancerClient` | `0x7fef9e8` |
| `0xb8b4478` | `H1xANELoadBalancerDirectPathClient` | `0x7ff0070` |

`H11ANEInUserClient` also constructs a metaclass (name string `0x7450256`).
The big-struct dispatcher `0x8cbbb98` is reachable from **both** DirectPathClient
vtables (`0x7fef340`, `0x7ff0050`) → selector 2/5 are the DirectPathClient's
external methods.

`ANEDriver::newUserClient` (`0xfffffff008c1612c`) switches on `type`:

```
cmp w24,#1 ; b.eq 0x8c16204      ; type 1 -> metaClass @0x7fefa60
cmp w24,#6 ; b.eq 0x8c1646c      ; type 6 -> unsupported (0xe00002c9)
cmp w24,#4 ; b.ne 0x8c16310      ; else
0x8c16204: metaClass ptr @0x7fefa60 -> 0xb8b4478  = H1xANELoadBalancerDirectPathClient
0x8c16310: metaClass ptr @0x7fef3d8 -> 0xb8b4450  = H1xANELoadBalancerClient
```

So opening **`H1xANELoadBalancer` with type 1** builds an
`H1xANELoadBalancerDirectPathClient`, whose selector 2 (`structIn 0xc50`) drives
the symbolIndex write chain. The device census (`reports/scaler…§8`) already
records `H1xANELoadBalancer [1]` as app-openable.

**Correction to `results/newuserclient_type_map_2026-11-16.md`:** that doc states
`ANEDriver (AppleH11ANEInterface)` has "no compare on the type reg". The
disassembly shows `mov x24,x3; cmp w24,#1/#6/#4`. The type IS compared. The doc's
negative therefore needs re-verification before it is cited again.

## 4. Primitive shape [I from O]

A 32-bit store of the index value at `[obj+0x20] + index*16` (16-byte
granularity, index 32-bit → ±2^27 table span), value = the index, plus an OOB
read at the same address and a second OOB base `[obj+0x40] + index*0x200`.
This is a write-what-is-also-part-of-the-offset; not yet an arbitrary-value
write.

## 5. Open item — the trigger

The index is read from a mapping record (`ldr w22,[x10]`) that the ANE
program-load path writes into a kernel array; `x21` is the program/record object.
Whether selector 2's `structIn 0xc50` buffer carries the mapping records directly
(→ app-controlled index, no CoreML artifact needed) or only references a program
loaded earlier is the next thing to resolve. No device run performed; no panic.

## 5b. Live confirmation on the 16e (2026-12-09) [O]

Deployed helper, `anetype` probe, UDID <DEVICE_UDID_16E>:

```text
anetype H11ANEIn 1            -> open failed 0xe00002c7 (unsupported)
anetype H11ANEIn 4            -> open failed 0xe00002c7
anetype H1xANELoadBalancer 1  -> H1xANELoadBalancer type1 uid=501
    sel 0 st=0x88            -> 0x00000000   (connect works)
    sel 2 st=0xc50           -> 0xe00002c2   (Big-table DoProgramCreate reached)
    sel 5 st=0x828 si=1      -> 0xe00002f0   (Big-table PIBMI reached; state error)
    sel 6 st=0x828           -> 0xe00002f0
    every small-table size   -> 0xe00002c2   (size mismatch)
```

Interpretation: the type-1 client accepts only the **big-table** shapes. Every
small-table shape returns `kIOReturnBadArgument` because its `structureInputSize`
does not match the dispatch entry — i.e. the type-1 `H1xANELoadBalancer` client is
the DirectPathClient (`@0x7ff03c8`) and nothing else. `sel5`/`sel6` (`0x828`)
reach the handler and fail at a *state* check (`0xe00002f0`), not at size
validation. This is the PIBMI consumer, reachable from uid 501 on the live 16e.

Consequence: the reachability in §2–§3 is confirmed on hardware. The A15-side
"unreachable" verdict is a build artifact of the A15 service layout.

## 5c. Data-flow trace of the written value [O/I, subagent-verified]

Walking up from `0x8c2660c`:

- `x21` is not a caller argument: `ldur x21,[x29,#-0x78]` @ `0x8c23c4c`, the first
  out-param of `bl 0x8c1e808` (a registry/list walk) — a **persistent kernel
  object**.
- The OOB value `w22` is `[x4+0x98] + w5*0xb40 + 0x204 + idx*4` with
  `x4 = x21+0x1f20`; `x4+0x98` (=`obj+0x1fb8`) is a kernel-computed pointer
  (`str x9,[x19,#0x1fb8]` @ `0x8c4f34c`), and the block `obj+0x1f20..0x2008` is a
  byte-for-byte copy of a source struct (`bl 0x8d66480` @ `0x8c4f1b0`, src
  `[source+0xd8]`). So `symbolIndex` is a **kernel-built** field, not read raw
  from this call's `structureInput`.
- That source struct is delivered to `buildProgramInfo` (`0x8c4f0f0`) by
  `0x8c1d9f0`, which has **no** `bl` caller in `__TEXT_EXEC` and no data
  reference → indirect/vtable dispatch. The app buffer (`args+0x30`) does reach
  the construction path (`0x8c21ec0` reads `[A+0x820]`, `[A+0xc2a]`), so the index
  is app-influenced through the parse, but direct arbitrary control of the written
  value is **[I]**, not closed statically from the kernelcache alone.
- A partial guard exists: `w22` must equal a descriptor-table entry
  (`ldr w8,[x23,#4]; cmp w8,w22` @ `0x8c26718`). The defect is entry-count
  (`[x24]+0x1090`) vs. array extent (`[x21+0x20]`), not a raw index.

## 5d. The store object IS the `buildProgramInfo` copy target [O]

Follow-up trace (this session) tightens §5c. The store function's object `x4`
is not a separate record: both direct callers of `0x8c2660c` pass

```asm
0x8c24530  mov  w8, #0x1f20
0x8c24534  add  x4, x21, x8       ; caller 0x8c24548
0x8c24718  mov  w8, #0x1f20
0x8c2471c  add  x4, x21, x8       ; caller 0x8c24730
```

so inside the store fn `x21 = obj + 0x1f20` — the **same region**
`buildProgramInfo` (`0x8c4f0f0`) fills with `str q0,[x0,#0x1f20]` …
`str q3,[x0,#0x1fc0]` from its source argument. The write site therefore reads
every operand out of that one copied struct:

| field | meaning | consumers |
|---|---|---|
| `[obj+0x1f40]` | array base (`x21+0x20`) | OOB read `0x8c267b4`, store `0x8c26a54`, `[x21+0x40]+idx*0x200` |
| `[obj+0x1f68]` | array count (`x21+0x48`) | **B's added bound** `cmp w19,[x22+0x48]` @ `0x8ccb4c8` |
| `[obj+0x1fb8]` | index-array ptr (`x21+0x98`) | `ldr w22,[x10]` @ `0x8c266d4` (the written value) |

Consequence: the base, the bound, and the written value all come from the
**same** struct. If that struct is app-derived, this is a full arbitrary
read/write (attacker picks base, size, and stored value coherently); if it is
kernel-built, the defect stays a desync between a descriptor-table count
(`[x24]+0x1090`) and the array extent (`obj+0x1f68`). Which one holds is decided
solely by the origin of the `buildProgramInfo` source struct, which arrives
through `0x8c1d9f0` — **no direct `bl` caller** (indirect/vtable) and its `x2`
is a request struct only (`ldr x20,[x2]` → `bl 0x8c17834`). Not closable from
the kernelcache alone; needs the ANE program format or a dynamic trace.

## 5e. Origin of the `buildProgramInfo` source — RESOLVED: kernel-built container, app-influenced scalars [O/I]

This closes §5d. Trace (all VAs in A `24A446`; `x21` is the source struct
copied by `buildProgramInfo`).

**1. What `buildProgramInfo` copies [O].** `0x8c4f0f0`:
```asm
0x8c4f110  mov  x20, x1               ; source struct
0x8c4f118  ldp  q0, q1, [x1]          ; source[0x00..0x20]
0x8c4f120  str  q2, [x0, #0x1f40]     ; source[0x20..0x30]
...                                    ; verbatim through source[0xd0]
0x8c4f164  ldr  x8, [x1, #0xe0]
0x8c4f168  str  x8, [x0, #0x2000]     ; source[0xe0] -> obj+0x2000
0x8c4f1a0  ldr  x1, [x20, #0xd8]      ; memcpy SRC = source[0xd8]
0x8c4f1ac  mov  x2, x22               ; memcpy LEN = source[0xe0]
0x8c4f1b0  bl   #0xfffffff008d66480   ; memcpy shape (x0=dst,x1=src,x2=n) [I]
```
So the copy is **exactly 0xE8 bytes** — identical to the selector's structureInput
gate `0x8cbcf50 cmp x9,#0xe8` (with `0x8cbcf44 cmp x8,#0xd88`). `source[0x48]`
becomes `obj+0x1f68` (the count B bounds at `0x8ccb4c8`); `source[0x98]` becomes
`obj+0x1fb8` (the index-table pointer).

**2. The source `x1` = `x21` [O].** Delivered `0x8cb6ca4 mov x2,x21` →
`0x8cb6ca8 bl 0x8cb6ce0` → `0x8cb6d38 mov x2,x21` → `0x8cb6d44 bl 0x8c1d9ec`
(`x23=x2`) → `0x8c1dbe0 mov x1,x23; bl 0x8c4f0f0`.

**3. `x21` is kernel-populated [O].** In `0x8cb6618`: `0x8cb6734 mov x21,x0`
(result of vtable getter `[obj+0x78]()` on `[sp+0x38]`; error path `0x8cb6818
mov x21,#0`). Then a **sizing/validation pass** at `0x8cb6a0c..0x8cb6b20` runs
on it:
```asm
0x8cb6a48  ldr  x8, [x16, #0x78]!      ; getter on x22
0x8cb6a50  blraa x8, x16
0x8cb6a54  str  x0, [x21, #0xd8]       ; <-- data ptr is KERNEL-SET (getter result)
0x8cb6a58  ldr  w10, [x21, #0x94]      ; scalar (read)
0x8cb6a5c  cmp  w10, #0x100  ; b.hi    ; bound on 0x94
0x8cb6a64  ldr  w8,  [x21, #0x90]      ; scalar (read)
0x8cb6a68  ldr  w9,  [x21, #0x48]      ; count  (read, NOT written here)
0x8cb6a6c  ldr  x11, [x21, #0xe0]      ; length (read)
0x8cb6a70  add  x12, x9, x8 ; mul #0x294 ; umaddl w10,#0xb40
0x8cb6a84  cmp  x11, x10     ; b.hs     ; size gate
0x8cb6b20  add  x10, x0, x9, lsl #2    ; base = buffer + count*4
0x8cb6b34  stp  x0, x10, [x21, #0x18]  ; <-- obj+0x1f38/0x1f40 COMPUTED
...        writes x21+0x28,0x38,0x50,0x60,0x70
0x8cb6c6c  str  x9, [x21, #0x98]       ; <-- index-table ptr COMPUTED
```

**4. Decision [O/I].** The `buildProgramInfo` source is a **kernel-built
container**, not a raw app buffer:
- the data pointer (`source+0xd8`) and the index-table pointer
  (`source+0x98` → `obj+0x1fb8`) are **written by the kernel** (getter result /
  `buffer + count*4`); the app cannot choose them;
- the count (`source+0x48`) and the size scalars (`source+0x90/+0x94/+0xe0`) are
  **read** on this path, i.e. app-influenced through the exact-size-gated
  structureInput parse, but validated (`cmp w10,#0x100`; size gate).

Therefore §5d's "if app-derived ⇒ coherent arbitrary R/W" branch is **false**.
The ANE defect is a **count ↔ extent desync** (allocated extent
`obj+0x1f40 = buffer + count*4` vs. the descriptor-table count `[x24]+0x1090`),
and the store operand is a **kernel-computed pointer entry**
(`[x21+0x98] + w5*0xb40 + …`). Ceiling = a bounded, descriptor-table-validated
OOB write (`w22` must equal `[x23+4]`, `0x8c26718`) — not arbitrary write.

Remaining to reach a primitive: prove the descriptor-table count `[x24]+0x1090`
can exceed `obj+0x1f68` (needs the ANE program format or a dynamic trace), or
find a second path that lets the app set `source[0x48]` directly. Neither is a
kernelcache-only step.

## 5f. The unbounded index: count/extent desync, and the write site [O/I]

Store fn `0x8c2660c` (A), called with `x4 = copy = obj+0x1f20`
(`0x8c24534 add x4,x21,#0x1f20`), `x1 = &(copy of *x19)` (descriptor table
source), `x7 = &counter`:

```
0x8c26640 ldr  x8, [x4, #0x98]        ; x8 = copy+0x98 = index-table base (obj+0x1fb8)
0x8c26664 ldr  w9, [x10]              ; outer count = *(base + w5*0xb40 + 0x600)
0x8c2668c (loop i = x28)
0x8c266d4 ldr  w22, [x10]             ; INDEX  w22 = *(base + w5*0xb40 + i*4 + 0x204)
0x8c266dc ldr  x20, [x24]             ; x20 = *(arg1) = descriptor table
0x8c266e0 ldr  w8, [x20, #0x1090]     ; descriptor COUNT
0x8c266f0 (loop j = x19)
0x8c266f4 add  x23, (x20+0x90), j*16  ; descriptor entry
0x8c26708 ldr  w8,[x23,#0xc]; cmp #1  ; entry.type == 1
0x8c26714 ldr  w8,[x23,#4];  cmp w8,w22 ; entry.val4 == w22   <-- the ONLY gate on w22
0x8c26798 ldr  x9, [x21, #0x20]       ; copy+0x20 = array base
0x8c267a4 x12 = x9 + w22*16           ; <-- index by w22, NO BOUND
0x8c267b4 ldr  w9, [x12]
...
0x8c2677c ldr  x9, [x21, #0x40]       ; copy+0x40
0x8c26780 x11 = x9 + w22*0x200        ; <-- index by w22, NO BOUND
```

**B's fix** (`0x8ccb4c0` region): `ldr w19,[x10]; ldr w8,[x22,#0x48]; cmp w19,w8;
b.hs trap` — binds the index to `< copy+0x48`. A **omits exactly that check**.

**Two independent, unbounded quantities:**
1. the **index** `w22` (from `copy+0x98`), used at `copy+0x20 + w22*16` and
   `copy+0x40 + w22*0x200`;
2. the **descriptor count** `[desc+0x1090]` (`desc = *(arg1)`), which bounds the
   `j` loop over `desc+0x90+j*16`.

`copy+0x48` = source+0x48 (count) and `copy+0x98` = source+0x98 (index-table
ptr); both came from the same `0xe8` source struct (buildProgramInfo copies
them verbatim). `source+0x98` is a **pointer into the parse-derived data buffer**:
the sizing pass sets it `0x8cb6c6c str x9,[x21,#0x98]` with `x9 = base +
f(count, +0x90)` and `base = [x22+0x78]()` = the getter result that is also
`source+0xd8`, and `buildProgramInfo` memcpy's `source[0xe0]` bytes from
`source[0xd8]` (`0x8c4f1a0`). So the **index values live in the app-influenced
parse buffer** `[I, strongly supported]`.

**Answer to the open question [I]:** the index **can** exceed the count. The
count (`copy+0x48`) and the index table (`copy+0x98`, inside the parse buffer)
are both parse-derived and are never cross-validated in A; B adds exactly that
cross-validation. The descriptor count `[desc+0x1090]` is a *separate* object
and only bounds the search — it does not bound the array extent.

**Ceiling (first write-shaped result this session) [I]:**
- OOB u32 **read** at `copy+0x20 + idx*16` and `copy+0x40 + idx*0x200`;
- OOB u32 **write** of the app-influenced index value at
  `slot_base + 0x7fc + n*4` (`0x8c26a54 str w22,[x12]`), where
  `slot_base = x14 + slot*0xc00` and `n = [slot_base+0x7f8]` is a per-slot
  counter incremented once per match with **no capacity check in A**
  (the slot's 4-byte array ends at `+0x7fc+0x400`; the 8-byte pointer array at
  `0x8c26a28` ends at `+0x800+0x400` ⇒ OOB once `n > 0x80`).

To turn this into a run: the app must drive this selector with a coherent
`0xe8`/`0xd88` structureInput whose index-table values exceed `count`
(needs the ANE program format), or a dynamic trace must confirm the buffer fill.
No kernel read/write has been observed; this is a static ceiling, not a
demonstrated primitive.

## 6. Reproduce

```sh
A=lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5
~/pwnenv/bin/python lab/kc/method_table.py "$A" com.apple.driver.AppleH16ANEInterface --style 2022
~/pwnenv/bin/python lab/kc/va_disasm.py "$A" 0xfffffff008c2660c 358   # vulnerable site
```
