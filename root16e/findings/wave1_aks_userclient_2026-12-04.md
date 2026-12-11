/**
 * [INPUT]: flat target `kernelcache.release.iPhone17,5` (build 23E254,
 *          iPhone17,5 / t8140 / arm64e); `lab/kc/kext_func_diff._regions`;
 *          capstone arm64; the prior pass
 *          `findings/aks_23E254_relocalization_2026-12-03.md` (first-41
 *          selector map + 27-site memmove scan); the 24A446 reference
 *          `results/sub_aks_deep_2026-11-28.md`; `root16e/leads.md` row 19.
 * [OUTPUT]: locates `AppleKeyStoreUserClient::externalMethod` on 23E254
 *           (VA + its sole vtable chained-fixup pointer), the per-action gate
 *           wrapper, the selector dispatcher and its 163-entry relative table;
 *           maps every selector 1..0xa3 to its handler; and reports the
 *           whole-surface copy/index verdict, with the structureInput
 *           (descriptor, 0x1000-capped) and structureOutput (zeroed, never a
 *           copy length) paths audited explicitly.
 * [POS]: closes the "custom dispatch, no located table" half of `leads.md`
 *        row 19 for `com.apple.driver.AppleSEPKeyStore` on the target build.
 *        Host-only static disassembly; does NOT redo the 27-site memmove
 *        provenance scan or the 24A446 dive, both cited. No device command.
 */

# AppleSEPKeyStore user-client external-method audit — `23E254`

Target: `kernelcache.release.iPhone17,5`, build `23E254` (iOS 26.4.1),
iPhone17,5 / t8140 / arm64e. Host-only static disassembly (capstone,
`skipdata=True`). Every address is a static VA in the flat kernelcache
(KASLR-slide-relative at runtime). Facts are **[O]bserved** in this build unless
tagged **[H]**ypothesis. Standing verdict unchanged: `kread backend: NONE`,
`kwrite backend: NONE`.

Kext: **`com.apple.driver.AppleSEPKeyStore`** — `__TEXT_EXEC.__text` @
`0xfffffff0091b0e40`, size `0x3c938`; the user-client class string is
`AppleKeyStoreUserClient`.

Reproduce: `cd /path/to/sptm-lab && python3 root16e/findings/data/wave1_aks_userclient.py`
(full per-selector census cached at `root16e/findings/data/aks_userclient_census_23E254.txt`).

---

## 0. Result in one line

`AppleKeyStoreUserClient::externalMethod` is **`0xfffffff0091c9870`**; it
PAC-signs the per-action gate callback `0xfffffff0091c00cc` (key `0xbd41`) and
calls it through `this+0x110`→vtable+0xe8. The gate calls the 163-selector
dispatcher `0xfffffff0091c0134`. Across all 163 selectors there is **no
caller-controlled length, size, or index that reaches a `memmove`/copy/alloc**,
no `str [xN, xM]` args-derived indexed store anywhere in `__text`, and
`structureOutput`/`structureOutputSize`/`structureOutputDescriptor` are only
ever **zeroed**, never used as a copy length or destination. `structureInput`
is consumed only through its memory-descriptor form, capped at `0x1000`.

---

## 1. Entry anchors `[O]`

| anchor | 23E254 VA | how identified |
| --- | --- | --- |
| `externalMethod` (user-client override) | **`0xfffffff0091c9870`** | the **only** `__const` chained-fixup pointer in the image whose low-32 rebase target is inside AKS `__text` for a class method; at VA `0xfffffff007fa00a0` (file `0xf9c0a0`) |
| per-action gate callback | `0xfffffff0091c00cc` | `pacia x16, #0xbd41` of `0x91c00cc` at `0x91c9930`, passed as `x1` into the external method's dispatch |
| selector dispatcher | `0xfffffff0091c0134` | `bl` target of the gate at `0x91c010c`; `pacibsp`; `subs w28,w1,#1`; `cmp w28,#0xa2; b.hi` |
| relative jump table | `0xfffffff0091c8508` | `adrp x17`+`add #0x508` feeding `ldrsw x16,[x17,x16,lsl#2]`; base for the `adr`+`add`+`br` is `0xfffffff0091c0224` |
| selector count | 163 entries (sel 1..0xa3) | `cmp w28,#0xa2`; `b.hi`; table length |

**externalMethod `0x91c9870` body `[O]`** (x0=this, w1=selector, x2=args):

```text
91c9894  mov   x21, x2                 ; x21 = args
91c989c  mov   x22, x0                 ; x22 = this
91c9914  ldr   x0, [x22, #0x110]       ; service object
91c9918  ldr   x16, [x0]               ; vtable
        autda x16, x17 (#0xcda1)
91c9928  ldr   x9, [x16, #0xe8]!       ; dispatch method
91c9930  adrp  x16, #0x91c0000
91c9934  add   x16, x16, #0xcc         ; -> 0x91c00cc  (the gate)
91c9938  mov   x17, #0xbd41
91c993c  pacia x16, x17
91c9940  mov   x1, x16                 ; callback
91c9944  mov   x2, x19                 ; selector
91c9948  mov   x3, x21                 ; args
        blraa x9, x17
```

It has **no direct `bl` caller** in AKS `__text` (`[O]`, count 0): it is a
virtual override reached through the `AppleKeyStoreUserClient` vtable, which is
exactly the single `__const` pointer at `0xfffffff007fa00a0`. This resolves the
prior pass's open item ("the 24A446 `externalMethod` itself is a thin caller of
the gate and was not separately located here").

The gate **`0x91c00cc`** snapshots the three arguments, calls a lock
`0xfffffff0091ca398` (keyed on the string at `0xfffffff00761c96`), calls the
dispatcher, releases the lock, and `retab`s `[O]`. It has **no stored pointer
and no `bl`** in the image (`[O]`, both counts 0): it exists only as the
`pacia`-signed value built inline by `externalMethod`.

---

## 2. Dispatcher and selector space `[O]`

Dispatcher `0xfffffff0091c0134` prologue:

```text
91c0158  mov   x22, x0                 ; this
91c016c  mov   w20, #0x2c2 ; movk #0xe000,lsl#16   ; 0xe00002c2 (not-permitted)
91c0178  ldr   x0, [x23, #0xd8]!       ; gate object at this+0xd8
91c017c  cbz   x0, reject
91c0180  mov   x19, x2                 ; x19 = args
91c0184  mov   x25, x1                 ; x25 = selector
91c0188  ldr   x21, [x23, #8]          ; gate+8
91c018c  subs  w28, w1, #1
91c01b0  ldr   x16, [x0] ; autda #0xcda1
91c01c0  mov   x17, #0x2d0
91c01c8  ldr   x8, [x16+0x2d0] ; blraa    ; gate action, (gate, this)
...
91c01ec  cmp   w28, #0xa2              ; selector-1 range key
91c01f0  b.hi  0x91c5ef0
...      adr x17,#0x91c8508 ; ldrsw x16,[x17,x16,lsl#2] ; add ; br
```

The dispatch state carried to every handler is `x19=args`, `x22=this`,
`x25=selector` (raw register state; the handlers are reached by `br x16` from
the table, not by a normal call). Handler VA = `0x91c0224 + int32(table[i])`.

163 table entries decode to **127 distinct handlers**. Nine handlers are shared
by more than one selector (`[O]`):

```text
0x91c7a40  reject epilogue  <- 25,28,29,47,59,60,61,62,102,103,134,136
0x91c0230  scalar gate      <- 45,46,48,52,56,64,109,116,148,161
0x91c037c  tail group       <- 74,75,76,77,78,79,84,85,99
0x91c4f6c  big handler      <- 26,27,100,101
0x91c0430  shared           <- 21,22
0x91c0494  shared           <- 69,140
0x91c0628  shared           <- 92,157
0x91c03d8  shared           <- 106,156
0x91c0558  shared           <- 123,154
```

The 127 distinct-handler count and the first-41 map match
`aks_23E254_relocalization_2026-12-03.md` exactly (`[O]` re-derived).

---

## 3. `IOExternalMethodArguments` field map used by AKS `[O]`

Empirically established from loads/stores **inside the handlers** (x19 = args):

| off | field | evidence |
| --- | --- | --- |
| `+0x20` | `scalarInput` (ptr) | `0x91c0280 ldr x8,[x19,#0x20]; ldr w2,[x8]` (deref first scalar) |
| `+0x28` | `scalarInputCount` | `0x91c0234 ldr w8,[x19,#0x28]; cmp w8,#3` |
| `+0x30` | `structureInput` (ptr) | freed at `0x91dc730` |
| `+0x38` | `structureInputSize` | `0x91dc738 ldr x20,[x19,#0x38]` (free length) |
| `+0x40` | `structureInputDescriptor` | `0x91b1434 ldr x0,[x0,#0x40]` |
| `+0x48` | `scalarOutput` (ptr) | `0x91c1e3c ldr x9,[x19,#0x48]` |
| `+0x50` | `scalarOutputCount` | `0x91c0240 ldr w8,[x19,#0x50]; cbnz -> reject` |
| `+0x58` | `structureOutput` | **never accessed** |
| `+0x60` | `structureOutputSize` | only `0x91c56d8 str wzr,[x19,#0x60]` |
| `+0x68` | `structureOutputDescriptor` | only `0x91c4e04 ldr x8,[x19,#0x68]; cbz` |
| `+0x70` | `structureOutputDescriptorSize` | only `0x91c4e0c str wzr,[x19,#0x70]` |
| `+0x78` | `structureVariableOutputData` | **never accessed** |

*(A stray `str w0,[x19,#0x38]` at `0x91ece04` is inside func `0x91ecd00` where
`x19` is an **internal** object — `str w0,[x19,#0x34]` precedes it and
`add x2,x19,#0x40` follows — not the args pointer; it is excluded.)*

---

## 4. Per-selector census `[O]`

Full table in `data/aks_userclient_census_23E254.txt` (163 rows + the global
touch list). Classes:

* **scalar-only** (majority): read `scalarInput`/`scalarInputCount`, gate on
  `scalarOutputCount`, call internal helpers. No structure pointer touched.
* **reject** (`0x91c7a40` direct): sel 25,28,29,47,59,60,61,62,102,103,134,136
  — unsupported, return the `0xe00002c2`/reject code.
* **structured-input** (42 selectors call the descriptor helper `0x91b1420`):
  `3,6,10,11,24,26,27,39,40,41,43,44,49,50,54,57,58,63,68,80,81,87,88,93,96,98,
  100,101,104,108,111,112,114,117,119,120,123,128,135,144,154,159`.
* **internal-dispatch** (73 selectors call `0x91bf680`): thin stubs that lift
  `scalarInput[0]` (or a second scalar) into `w2` and call the in-kext
  `AppleKeyStore` method dispatcher with a hard-coded internal selector (e.g.
  sel 159 → `mov w1,#0x9f`; sel 26/27 → `mov w1,#0x7e`). All three operands are
  scalars/stack; no structure buffer is passed.

**Whole-`__text` totals (`[O]`):**

* args-derived indexed stores `str [xN, xM]` / `stur [xN, xM]` with x19-derived
  index: **0** (none exists — no selector can choose a write address).
* `memmove` (`0xfffffff00a658af0`) directly inside a handler extent: **0**.
* `structureOutput` (+0x58) loads: **0**; `structureVariableOutputData` (+0x78):
  **0**.
* `structureOutputSize` (+0x60) stores: **1** (`str wzr`); loads: **0**.
* `structureInputSize` (+0x38) loads: **1** (ctx destructor free).

---

## 5. `structureInput` path — descriptor, capped `0x1000` `[O]`

Handlers that take structured input call `0xfffffff0091b1420(args)`:

```text
91b1434  ldr  x0, [x0, #0x40]      ; args->structureInputDescriptor
91b1438  cbz  x0, 0x91b14e4        ; no OOL descriptor -> other path
         ldr  x16,[x0] ; autda #0xcda1
91b144c  ldr  x8, [x16, #0xe8]!    ; descriptor method
91b1450  mov  w1, #0x1000          ; <-- fixed 0x1000 cap
         blraa x8, x16
91b1474  ldr  x8, [x16, #0x78]!    ; length method
91b1494  ldr  x8, [x16, #0x88]!    ; map method -> (addr,len)
91b14ac  bl   0xfffffff00ad1e580   ; OSData::withBytes(addr,len)
```

So the effective input bound is the descriptor's fixed `0x1000` request, not the
caller's `structureInputSize`. The inline `structureInput` (+0x30) buffer is
only ever **freed** (using `structureInputSize` as the free length) by the args
destructor `0x91dc6f8` (`ldr x20,[x19,#0x38]; ... bl free(x0,x20)`) — no read of
its contents anywhere in AKS `__text` (`[O]`). This matches the 24A446 dive
("the IOKit allocation of exactly that size is the bound").

---

## 6. `structureOutput` / copyOUT path — zeroed, never a length `[O]`

There is **no** site that reads `structureOutput` (`+0x58`), and no site that
uses `structureOutputSize`/`structureOutputDescriptorSize` as a copy length.
The only two output-finalisation blocks are:

**sel 159** (`0x91c4dc0–0x91c4e10`) — output is produced on the **kernel stack**
by `0x91bc9a0` (out-params at `sp+0xd0` = ptr, `sp+0xc0` = len), then copied by
the bounded helper `0xfffffff00a658000` with `length = min(len, len)`; the args
descriptor fields are then suppressed:

```text
91c4db4  ldr  x0, [sp, #0xd0]      ; produced ptr
91c4db8  cbz  x0, 0x91c4e04
91c4dbc  ldr  w1, [sp, #0xc0]      ; produced len
91c4dc0  cbz  w1, 0x91c4e04
...
91c4df0  bl   0xfffffff00a658000   ; bounded copy, len from sp+0xc0
...
91c4e04  ldr  x8, [x19, #0x68]     ; structureOutputDescriptor
91c4e08  cbz  x8, 0x91c56d8        ; none -> zero structureOutputSize
91c4e0c  str  wzr, [x19, #0x70]    ; present -> zero descriptor size
```

**sel 26/27/100/101** (`0x91c56d8`):

```text
91c56d8  str  wzr, [x19, #0x60]    ; structureOutputSize = 0
```

`0xa658000` (core) is itself bounded: `cmp x3,x1; csel x8,x3,x1,lo` —
`length = min(x1,x3)`, rejecting a null pointer and a negative length. The copy
length comes from the internally-produced `(ptr,len)`, never from args. The
`0xad1e62c` call immediately before it is a virtual method on a core singleton,
not an args-derived address.

Consequence: AKS returns values only through `scalarOutput` (`+0x48`, bounded by
`scalarOutputCount` `+0x50`) and the internal `(ptr,len)` copy; it never writes
through a caller-shaped out-of-line result buffer.

---

## 7. `memmove` recheck `[O]`

The kext calls the canonical move helper `0xfffffff00a658af0` at **27** sites —
the same 27 as the prior pass, at the same addresses (list in
`data/aks_userclient_census_23E254.txt` §"all memmove call sites"). None is
inside a handler extent; the prior length-provenance scan found every length to
be an immediate clamp, a `min()` against an internal size, a value already
compared to a capacity, or an allocator size stored with the pointer — and
**none** load `structureInputSize`. Re-derived here without change.

---

## 8. Negatives (explicit) `[O]`

* No `bl`/`b`/literal/fixup to the gate `0x91c00cc` anywhere in the image; it is
  built only by the inline `pacia` in `externalMethod`.
* No args-derived indexed store (`str [xN, xM]`) in AKS `__text` (count 0).
* `structureOutput` and `structureVariableOutputData` are never accessed.
* `structureOutputSize`/`structureOutputDescriptorSize` are only stored zero.
* `structureInputSize` is used only as a free length; the input data path is the
  descriptor helper, capped at `0x1000`.
* No selector routes a caller value into a `memmove`/`memcpy`/stride store; the
  73 internal-dispatch stubs pass scalars only.

**Hypothesis (not needed for the verdict):** the non-scalar crypto payload
handling lives behind the in-kext `AppleKeyStore` dispatcher `0x91bf680` and the
SEP transport, which is outside the user-client argument surface audited here.

---

## 9. Verdict

`[O]` `AppleKeyStoreUserClient::externalMethod` is `0xfffffff0091c9870`; the
custom dispatch is the gate `0x91c00cc` + dispatcher `0x91c0134` + relative
table `0x91c8508` (163 entries, base `0x91c0224`), exactly the shape the prior
relocalization inferred. `[O]` Across all 163 selectors, **no caller-controlled
length, size, or index reaches a `memmove`/copy/alloc**, and no selector can
choose a write address. The AppleSEPKeyStore user-client surface is a
scalar/descriptor input surface with zeroed structure-output; it is **not** a
kernel read/write primitive. This closes the AKS half of `leads.md` row 19 as a
static negative on `23E254`.

RUNG: NONE (below CRASH — no fault, leak, write, or exec primitive confirmed)

## 10. Reproduce (host-only)

```text
python3 root16e/findings/data/wave1_aks_userclient.py          # full census
# AKS __text 0xfffffff0091b0e40 size 0x3c938
# externalMethod 0xfffffff0091c9870  (__const fixup @ file 0xf9c0a0)
# wrapper/callback 0xfffffff0091c00cc (pacia #0xbd41 @ 0x91c9930)
# dispatcher 0xfffffff0091c0134 ; table 0xfffffff0091c8508 ; base 0x91c0224
# memmove 0xfffffff00a658af0 ; 27 sites ; 0 in a handler
# args-derived indexed stores: 0
```

