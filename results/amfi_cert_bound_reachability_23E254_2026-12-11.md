# AMFI cert/hash helper — static reachability and the "added bound" — 23E254

<!--
[INPUT]:  lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5 (T8140/iPhone17,5/iOS 26.4.1,
          297 kexts) and lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5 (T8140/iOS
          27.0.1, 300 kexts); lab/kc/va_disasm.py (segments/read_va/disasm); lab/kc/kcimage.py
          (containing_kext); lab/kc/funcstarts.py (LC_FUNCTION_STARTS membership); the §828 item 4
          lead and root16e/findings/coretrust_amfi_signing_delta_23E254_2026-12-03.md §2.2/§10.
[OUTPUT]: this receipt — the helper's entry mechanism is resolved; the trampoline and its owning
          table slot are BOTH unreferenced by code, pointer, or chained fixup; and the "23E254 is
          missing the 4..0x18 algorithm-id bound" premise is FALSIFIED (the bound is byte-identical
          in both builds).
[POS]:  the reachability close-out for the AMFI cert/hash helper. Consumer: §828 and the CoreTrust
        signing-delta finding, whose §2.2 delta claim this receipt revises.
-->

Date: 2026-12-11
Host-only static analysis. No device contact, no download, no target write.
`[O]` = observed in the named build. `[I]` = inferred. VAs are image VAs; base VA is
`0xfffffff007004000`, so file offset = VA − base for every file-backed segment here.

---

## 1. The claim under test [O]

The lead asks: is the AMFI cert/hash helper at 23E254 image VA `0xfffffff008ed40e8`
statically reachable, given that its only static entry is the PAC trampoline at
`0xfffffff008ed4294`, and that its owning table at `0xfffffff007f3b490+` is reported
unreferenced? It also asks for "the added bound" — the bound that the report says 23E254 lacks.

Premise to test: report §2.2 (`coretrust_amfi_signing_delta_23E254_2026-12-03.md`) presents a
`4 <= w20 <= 0x18` algorithm-id bound as a 27.0.1 addition. **This receipt falsifies that.**

## 2. Verdict up front

- **Bound delta: FALSIFIED [O].** The `4 <= w20 <= 0x18` bound is present in BOTH builds, with
  byte-identical encoding. 27.0.1 adds only a *widening* of the accepted algorithm-id set
  (§4). There is no missing bound in 23E254 at this site.
- **Helper reachability: UNREACHABLE-static [O].** The helper's only entry is the trampoline;
  the trampoline has 0 code references; its only pointer reference is one table slot; that slot
  and its whole region have 0 code, pointer, or chained references. Verdict and residual
  uncertainty in §8.

## 3. The bound is present in BOTH builds (byte-exact) [O]

Both sites are inside an `LC_FUNCTION_STARTS` function of `com.apple.driver.AppleMobileFileIntegrity`.

```asm
; 23E254  image VA 0xfffffff008ed41fc  (file off 0x1ed41fc)
;        bytes: 0x51001288 0x7100551f 0x540002e2
sub   w8, w20, #4          ; 0x51001288
cmp   w8, #0x15            ; 0x7100551f
b.hs  #0xfffffff008ed4260  ; 0x540002e2   -> reject path

; 27.0.1  image VA 0xfffffff00920f55c  (file off 0x220f55c)
;        bytes: 0x51001288 0x7100551f 0x540002e2   (IDENTICAL)
sub   w8, w20, #4          ; 0x51001288
cmp   w8, #0x15            ; 0x7100551f
b.hs  #0xfffffff00920f5c0  ; 0x540002e2   -> 27.0.1 divergence point
```

`b.hs` on `(w20-4)` rejects when `w20-4 >= 0x15` unsigned, i.e. it **accepts `4 <= w20 <= 0x18`**
(and rejects the underflow lane `w20 < 4`). The three instruction words are identical, so this
bound is NOT a 27.0.1 addition. It is not an "added bound" in 23E254 because it is not absent.

Surrounding context is also identical in shape (23E254 `0x8ed41f0` / 27.0.1 `0x920f550`):
`bl <id-check>` ; `tst w0, #0xff00` ; `b.eq` ; then the bound; then `ldr x0, [x21, #0x20]`.

## 4. The ONE genuine 27.0.1 delta here: an algorithm-id widening [O]

At the `b.hs` target, 27.0.1 inserts a two-condition branch that 23E254 does not have:

```asm
; 27.0.1  image VA 0xfffffff00920f5c0  (file off 0x220f5c0)
;         bytes: 0x51006a88 0x7100091f 0x54fffd03
sub   w8, w20, #0x1a       ; 0x51006a88
cmp   w8, #2               ; 0x7100091f
b.lo  #0xfffffff00920f568  ; 0x54fffd03   -> accept lane (same target the bound jumps past)
cmp   w20, #0x19           ; 0x7100669f
b.eq  #0xfffffff00920f5f0
```

`sub/cmp/b.lo` accepts `w20` in `{0x1a, 0x1b}`; the following `cmp w20, #0x19` accepts `0x19`.
So 27.0.1 accepts `{4..0x18} ∪ {0x19,0x1a,0x1b}` where 23E254 accepts `{4..0x18}`. This is a
*feature addition* (new algorithm ids), exactly as the report's own §10 calibrated candidate 3 —
not a security fix, and not an absent-bound problem. Bounded value: `w20` is the algorithm id;
it is written as a descriptor byte (`strb w20, [x19, #8]`) and passed to `0x8ed398c`, a 32-bit
CAS/link helper (`ldr/casl/stlr`, returns `0x80`) — a comparison/label consumer, not a size,
length, count, or array index [O].

## 5. Entry-mechanism resolution [O]

**The helper's only static entry is the trampoline.** Whole-image `bl`/`b` scan finds exactly
one branch into `0x8ed40e8`, at `0x8ed4298` — the trampoline's own `b`. The trampoline itself
has 0 branch references.

```asm
; 23E254  image VA 0xfffffff008ed4294  (file off 0x1ed0294)
;         bytes: 0xd503245f 0x17ffff94
bti  c                     ; 0xd503245f
b    #0xfffffff008ed40e8   ; 0x17ffff94   (pc-relative -0x1b0)

; 27.0.1 twin  image VA 0xfffffff00920f600  (file off 0x220f600)
;         bytes: 0xd503245f 0x17ffff91
bti  c                     ; 0xd503245f
b    #0xfffffff00920f448   ; 0x17ffff91   (pc-relative -0x1bc)
```

The trampoline is NOT an `__auth_stubs` ptable slot: its body is `bti c ; b`, not a
`braa x16, x17` / `autia… ; braa` stub. The lab's own `lab/kc/indirect_calls.py
--kext com.apple.driver.AppleMobileFileIntegrity` reports `slots=245 stubs=0 calls=0
targets=0`, i.e. AMFI exposes 0 resolvable auth stubs — so the helper is not GOT/stub-reachable.

What *does* reference the trampoline is a single PAC-signed function pointer in an AMFI
`__DATA_CONST` descriptor table:

```
23E254  slot 0xfffffff007f3b4c0 (file off 0xf374c0) = 0x801065a201ed0294
        low32 0x01ed0294 = image offset  -> 0xfffffff008ed4294 (the trampoline)
        high32 0x801065a2 = PAC
27.0.1  the twin slot sits at 0xfffffff0080be278 (different layout, 300 kexts) and carries
        the same PAC 0x801065a2 -> 0xfffffff00920f600
```

That slot is the ONLY word image-wide that names the trampoline; **0** words name the helper
`0x8ed40e8` directly [O].

## 6. Reference search on the owning table [O]

The table region at `0xfffffff007f3b490+` is a dense `__DATA_CONST` array of PAC-signed
pointers (low32 = image offset, high32 = PAC) interleaved with small integers — e.g.
`0x7f3b4b0 = 0x4`, `0x7f3b530 = 0x2` — an internal AMFI/CoreTrust descriptor array. Searches:

| search (23E254)                                            | hits |
|-----------------------------------------------------------|------|
| `bl`/`b` to trampoline `0x8ed4294`                          | **0** |
| `bl`/`b` to helper `0x8ed40e8`                              | 1 (the trampoline's own `b`) |
| `adrp`+`add/ldr/str` into slot range `[0x7f3b4b8,0x7f3b538)`| **0** |
| `adrp`+`add` into whole page `[0x7f3b000,0x7f3b700)`         | 53, none in `0x460..0x538` |
| chained low32 words into `[0x7f3b460,0x7f3b540)`            | **0** |
| whole-page chained words (page→page)                        | 14, none into the array |
| raw byte patterns: plain-64 & chained-low32 of base/array/slots | **0** each |

Positive control: the SAME page has 53 code references to *other* offsets (`0x38,0x78,0xb0,
0xc0,0xd8,0x120,0x158,0x200,0x290,0x294,0x2a4,0x2c0,0x2d8,0x390,0x398,0x5a8,0x5b8,0x5d0,
0x5e0,0x620,0x650,0x658,0x668,0x6a1,0x6a2,0x6a4,0x6a8,0x6b0,0x6b8`) — so the page is live and
scan-able; the array at `0x460..0x538` specifically is dead to code. The nearest computed bases
(`0x390/0x398/0x5a8/0x5b8`) are each followed by a DIRECT single load (`ldr x, [x8]`), no
register-indexed addressing — so nothing can stride from a live base into the `0x490` array.

27.0.1 parity (twin table slot `0x80be278`): `adrp` refs into `[0x80be270,0x80be320)` = **0**;
chained words into that range = **0**; whole-page histogram positive control present
(`0x148,0x368,0x3e0,…`) but **none** in `0x270..0x320`. Behaviour matches 23E254.

## 7. Kext attribution per VA [O]

Both builds, `kcimage.containing_kext`:

| VA (23E254)              | VA (27.0.1)              | kext |
|--------------------------|--------------------------|------|
| helper `0x8ed40e8`       | helper `0x920f448`       | `com.apple.driver.AppleMobileFileIntegrity` |
| trampoline `0x8ed4294`   | trampoline `0x920f600`   | `com.apple.driver.AppleMobileFileIntegrity` |
| table slot `0x7f3b4c0`   | table slot `0x80be278`   | `com.apple.driver.AppleMobileFileIntegrity` |
| table base `0x7f3b490`   | (table neighbour `0x80be270`) | `com.apple.driver.AppleMobileFileIntegrity` |

Both helper and trampoline are `LC_FUNCTION_STARTS` entries (23E254 AMFI `__TEXT` vmaddr
`0xfffffff007568030`, 898 starts; 27.0.1 `__TEXT` vmaddr `0xfffffff00764f180`, 917 starts), so
they are real functions, not data misread as code. Instructions were attributed via
LC_FUNCTION_STARTS, never by backward-scanning for `bti c`/`pacibsp`.

## 8. Verdict and residual uncertainty

**UNREACHABLE-static** for the helper `0xfffffff008ed40e8` under host-only static evidence.
The single entry path (trampoline → helper) terminates at a table slot with no code, pointer,
or chained-fixup reference, and no `__mod_init_func` / constructor names the table (the
whole-image raw sweep for the base and slot offsets returns 0). Residual `[I]`: a purely
runtime-computed base — a value produced by an initializer we cannot statically chase — is not
excluded by this method. Nothing observed supports such a path; no evidence found.

**Security read:** the premise driving this lead — a 27.0.1-hardened algorithm-id bound that
23E254 lacks — does not hold. The bound exists in both builds. The only real delta at the site
is a widening that accepts three more algorithm ids in 27.0.1. This receipt therefore revises
report §2.2; the report's §10 already flagged candidate 3 as a widening, and §10 is correct.

## 9. Next concrete step

Confirm there is no runtime-computed reference by checking whether any AMFI `IOModule`/payload
constructor writes the array base `0xfffffff007f3b460` into a global `__DATA` slot at load: scan
`__DATA`/`__DATA_CONST` for a post-init store whose source register was set by `adrp`+`add` to
`0xfffffff007f3b46*` (23E254) — a 0-result here closes the lead as UNREACHABLE-static.

---

## Appendix — reproduction (throwaway scripts under the session temp dir)

`$T` = the 23E254 kernelcache, `$R` the 27.0.1 kernelcache.

- Path verification: `kcimage` on both images → `iPhone17,5 / t8140`, kexts `297` / `300`.
- Disasm excerpts: `python lab/kc/va_disasm.py $T 0xfffffff008ed40e8 <n> --expect t8140`
  (and `…41e0`, `…4294`, `0x8ed398c`, `0x8ed39c4`).
- Branch refs: `branch.py $T 0xfffffff008ed40e8 0xfffffff008ed4294 0xfffffff008ed40e0`
  → helper 1, trampoline 0, neighbour 0.
- Table value/ref decode: `refs2.py $T 0xfffffff007f3b4b8 0xfffffff007f3b538` → 0;
  `refs2.py $T 0xfffffff007f3b000 0xfffffff007f3b700` → 53 (positive control offsets).
- Base-compute probe: `basecompute.py $T 0xfffffff007f3b000` → 0 sites for `add #0x460..0x538`.
- Chained words: `final.py selfpage $T 0xfffffff007f3b460 0xfffffff007f3b540` → 0;
  whole page → 14, none in the array. `final.py find $R 0x220b600` locates the twin slot.
- Raw byte sweep: 0 hits for plain-64 and chained-low32 encodings of base/slots.
- Parity: `refs2.py`/`final.py` on `$R` for `[0x80be270,0x80be320)` → 0 and 0.
