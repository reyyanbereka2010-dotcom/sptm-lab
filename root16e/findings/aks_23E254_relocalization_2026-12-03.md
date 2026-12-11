<!--
[INPUT]: flat target `kernelcache.release.iPhone17,5` (build 23E254,
         iPhone17,5 / t8140 / arm64e); `lab/kc/kext_semdiff.py:load_kext`;
         capstone arm64; the 24A446 method in `results/sub_aks_deep_2026-11-28.md`
         (externalMethod 0x917619c, dispatcher 0x916c778, table 0x9174d30).
[OUTPUT]: the target-build AppleSEPKeyStore user-client entry anchors
          (action wrapper, selector dispatcher, 163-entry relative jump table),
          the selector->handler map, and a 27-site `memmove` length-provenance
          scan; verdict on the `structureInput`->copy question.
[POS]: advances leads.md row 19 (locate `AppleKeyStoreUserClient::externalMethod`
       and the structureInput->copy path) on the *target* build, complementing
       the 24A446 deep dive which used symbols not available for 23E254.
-->

# AppleSEPKeyStore user-client re-localization on the target build (`23E254`)

Target: `kernelcache.release.iPhone17,5`, build `23E254` (iOS 26.4.1), iPhone17,5
/ t8140 / arm64e. Host-only static disassembly (capstone, `skipdata=True`). No
device interaction. All VAs are static (KASLR-slide-relative), tagged `[O]`
observed in the named build.

Kext: **`com.apple.driver.AppleSEPKeyStore`** (`kext_semdiff.load_kext`)
`__TEXT_EXEC.__text` @ **`0xfffffff0091b0e40`**, size `0x3c938`, 1014
functions. The user-client class string is `AppleKeyStoreUserClient` (audit
§5). The 24A446 analysis (`results/sub_aks_deep_2026-11-28.md`) used the KDK-27
`.dSYM`; that symbol context is absent for 23E254, so this pass re-derives the
entry points from code shape.


## 1. Entry anchors `[O]`

| anchor | 23E254 VA | how identified |
| --- | --- | --- |
| runAction / dispatch wrapper | `0xfffffff0091c00cc` | `bl` target of the only caller of the dispatcher; takes (x0=this, x1=sel, x2=args), locks via `0x91ca398`, calls dispatcher, unlocks, `retab` |
| selector dispatcher | `0xfffffff0091c0134` | `pacibsp`; `mov x22,x0`; `ldr x0,[x23,#0xd8]!`; `subs w28,w1,#1`; selector range check + relative-int32 table |
| relative jump table | `0xfffffff0091c8508` | `adrp x17`/`add #0x508` feeding `ldrsw x16,[x17,x16,lsl#2]`; base for the `adr`+`add`+`br` is `0xfffffff0091c0224` |
| selector count | 163 entries (sel 1..0xa3) | `cmp w28,#0xa2`; `b.hi`; table length |
| reject code | `0xe00002c2` | `mov w20,#0x2c2; movk w20,#0xe000,lsl#16` in the dispatcher prologue |
| gate object | `this+0xd8`, vtable `+0x2d0` | `autda x16, x17` with `movk x17,#0xcda1,lsl#48`; `mov x17,#0x2d0` |

The wrapper at `0x91c00cc` is the gate action (3-arg), matching the 24A446
shape "externalMethod runs action `…c70c` via `this+0x110` vtable+0xe8". On
23E254 that action is `0x91c00cc`; the 24A446 `externalMethod` itself is a
thin caller of the gate and was not separately located here.

## 2. Selector → handler map (first 41) `[O]`

Handler VA = `0x91c0224 + entry`; index `i` in the table is selector `i+1`.

```
sel   1 -> 0x91c1b68     sel 15 -> 0x91c26b0     sel 29 -> 0x91c7a40 (reject)
sel   2 -> 0x91c1b24     sel 16 -> 0x91c26e0     sel 30 -> 0x91c3140
sel   3 -> 0x91c184c     sel 17 -> 0x91c25b0     sel 31 -> 0x91c18d4
sel   4 -> 0x91c1abc     sel 18 -> 0x91c28d8     sel 32 -> 0x91c15fc
sel   5 -> 0x91c1890     sel 19 -> 0x91c17c0     sel 33 -> 0x91c25e0
sel   6 -> 0x91c1d44     sel 20 -> 0x91c1fc8     sel 34 -> 0x91c3388
sel   7 -> 0x91c1f24     sel 21 -> 0x91c0430     sel 35 -> 0x91c25a8
sel   8 -> 0x91c1604     sel 22 -> 0x91c0430     sel 36 -> 0x91c2de4
sel   9 -> 0x91c1d0c     sel 23 -> 0x91c27bc     sel 37 -> 0x91c331c
sel  10 -> 0x91c1958     sel 24 -> 0x91c22b8     sel 38 -> 0x91c2cc0
sel  11 -> 0x91c1be8     sel 25 -> 0x91c7a40 (reject)  sel 39 -> 0x91c324c
sel  12 -> 0x91c2284     sel 26 -> 0x91c4f6c     sel 40 -> 0x91c21e8
sel  13 -> 0x91c2160     sel 27 -> 0x91c4f6c     sel 41 -> 0x91c2a0c
sel  14 -> 0x91c1a50     sel 28 -> 0x91c7a40 (reject)
```

127 of the 163 entries are distinct handlers; `0x91c7a40` is the shared reject
epilogue, and `0x91c0430` is shared by sel 21/22 — the same pattern the 24A446
table showed (many selectors collapsing onto a shared gate).

## 3. `memmove` length-provenance scan `[O]`

The audit's open question (`findings/app_openable_uc_copy_audit_2026-12-03.md`
§6.1) is whether a caller-controlled length or offset feeds a copy inside the
handler bodies. The kext calls the kernel move helper `0xfffffff00a658af0`
(`memmove(dst=x0, src=x1, len=x2)`) at 27 direct sites. Disassembling the 11
instructions before each gives the length source:

| class | sites | length source |
| --- | --- | --- |
| **bounded by an immediate** | `0x91bc538` (`cmp w20,#0x40; b.hi`), `0x91db680` (`cmp x2,#0x10; b.hi`), `0x91e02ac` (`cmp w2,#0x28; b.hi`), `0x91ec1a4` (`cmp x2,#0x10; b.hi`), `0x91ec7f4` (`cmp w8,#0x18; b.hi`) | clamp fits the 0x40/0x10/0x28/0x18 destination |
| **bounded by `min()`** | `0x91da84c` (`csel w2,w10,w9,lo`, cap `0x50`), `0x91db878` (`csel w2,w8,w21,lo`), `0x91eb2a4` (`cmn w8,#5; b.hi`) | clamp is the smaller of two internal sizes |
| **bounded by compare-then-copy** | `0x91b13a0`, `0x91b3194`, `0x91b3694`, `0x91ec728` (`cmp … ; b.hi/b.lo` **before** the copy) | copy length <= a just-validated capacity field |
| **allocator-sized (alloc then copy same len)** | `0x91dabe0`, `0x91dcb84`, `0x91dd828`, `0x91eb328` | `kalloc(n)` then `memmove(...,n)`, `n` from the same internal field |
| **fixed immediate** | `0x91e4068` (`mov w2,#0x42`) | constant |
| **internal struct math** | `0x91ca5f0`, `0x91ca670`, `0x91ca6f8`, `0x91daa4c`, `0x91de014/094/10c/160`, `0x91ebc10` | length = `w2 * field` or `x9 - x8` between two pointers of the same allocated object |

Every length is one of: an immediate clamp, a `min()` against an internal size,
a value already validated by a preceding compare against a capacity, or an
allocator size written together with the pointer. **No site loads the length
from `args+0x58` (`structureInputSize`)** and none uses an
`args`-derived offset as a copy length. This is the same conclusion the 24A446
dive reached ("structureInputSize is never compared; the IOKit allocation of
exactly that size is the bound").

`0x91b189c` (inside the function at `0x91b1728`) is the one site whose length is
`[x21, x24]` — the freshly **stored capacity** returned by a virtual getter
(`[x16,#0xa0]` → `w0`), immediately after `cmp w22, w0; b.hs fail`. It bounds
`src` by the getter capacity, not by app input.

## 4. Verdict `[O]`

On the target build the AppleSEPKeyStore user-client copy surface is the same
class as 24A446: **no caller-controlled length or index feeds a copy**. The
remaining way an app could influence AKS memory is the *structure decode*
(each selector's `structureInput` is parsed field-by-field), which is not a
`memmove` length path; that decode is what the audit §5/§6 ranked as the next
pass and is unaffected by this result. No kernel read/write primitive is
claimed.

## 5. Reproduction

```
A=lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5
# anchors + table + memmove scan:
python3 - <<'PY'   # load_kext(A,"com.apple.driver.AppleSEPKeyStore"); see §1-3
PY
# kext __text: 0xfffffff0091b0e40 size 0x3c938 funcs 1014 [O]
# dispatcher 0xfffffff0091c0134 ; table 0xfffffff0091c8508 (163 x int32)
# memmove helper 0xfffffff00a658af0 ; 27 sites
```

