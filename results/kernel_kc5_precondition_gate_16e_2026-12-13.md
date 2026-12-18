<!--
[INPUT]: depends on the two iPhone17,5 (T8140 / 16e) kernelcaches under
         lab/kc/27.0.1/24A446__iPhone17,5/ and lab/kc/27.2.1/24B156__iPhone17,5/,
         read through lab/kc/va_disasm.py (VA->instruction, device guard) and
         lab/kc/funcattr.py (LC_FUNCTION_STARTS attribution). The hint that this
         class exists came from the third-party repo
         https://github.com/Kimi-2011/ios27-iosurface-uaf (out/KERNEL-STRONG27.md,
         out/KERNEL-CHECKS-2.md, its candidate "KC-5"); the repo's own addresses
         are iPhone18,2/T8150 and do NOT map here.
[OUTPUT]: the T8140/16e localization and byte-level A/B comparison of ONE
          core-kernel (com.apple.kernel) precondition gate: 24B156 prepends an
          8-instruction entry gate requiring (w1 & 0xC0) == 0xC0 to a function
          whose 24A446 body is otherwise instruction-identical. Exact VAs, the
          gate bytes, the reject code (kIOReturnBadArgument 0xE00002C2), the
          field map, a five-method reference census, and the lab-novelty check.
          Verdict: the gate is real but the function is **statically
          unreferenced on T8140 in both builds** -> clean negative, not a lead.
[POS]: the kernel-delta track receipt that (a) localizes a NEW 24A446->24B156
       core-kernel hardening gate on the lab's own target and (b) corrects the
       module's reference method: iOS kernelcaches carry no chained fixups, and
       data pointers are PAC-signed base-relative offsets, so raw-u64/adrp+add/
       fixup_walk scans return spurious zeros. It claims NO OOB/UAF and NO
       primitive; it fixes a device + a class + a reachability verdict.
-->

# Core-kernel `(w1 & 0xC0) == 0xC0` precondition gate added on 24A446 -> 24B156 (16e / T8140) -- unreferenced, clean negative

Date: 2026-12-13
Target: iPhone17,5 (T8140 / "16e") -- iOS 27.0.1 build **24A446** (vulnerable side)
        vs iOS 27.2.1 build **24B156** (fixed side).
Base: 0xfffffff007004000 (non-KASLR). All addresses are image VAs measured on
those two exact images; both pass `--expect t8140`.
Kext: `com.apple.kernel` (stripped, `nsyms=0`) in both builds.

Standing caveat: this receipt localizes a **changed function**. It does **not**
demonstrate an OOB, a UAF, a trigger, a primitive, `kread` or `kwrite`. The added
check is a precondition gate; see §5.

## 1. How it was found

The third-party repo `Kimi-2011/ios27-iosurface-uaf` (target **iPhone 17 Pro Max,
iPhone18,2 / T8150**) lists a core-kernel "missing precondition" candidate it
calls KC-5: 27.0.1 `0xb348450` -> 27.2 `0xb39e868`, where 27.2 adds
`mov w9,#0xc0 / bic w9,w9,w1 / cbnz w9,reject -> 0xE00002C2`. That repo's VAs do
**not** map here (different SoC). This receipt reproduces the class on the lab's
own t8140 images without transplanting any address, by scanning `__TEXT_EXEC` of
both builds for the literal shape `mov w9,#0xc0 ; bic w9,w9,w1 ; cbnz w9`.

Hits per build (the only delta of this shape):

| build | the `mov #0xc0 / bic / cbnz` gate |
|---|---|
| 24A446 | **absent** |
| 24B156 | present at `0xfffffff00b38e84c` (function entry) |

The two `and w1,w1,#0xc0` hits that also appear (`0xfffffff009cf9d0c` in A,
`0xfffffff009d3beb0` in B; and `0xfffffff00ac57b78` in A, `0xfffffff00ac9d0a8`
in B) are unrelated bitfield ops (`bfxil`) and an `#0xc00` triple that exist in
**both** builds -- not the KC-5 gate.

## 2. The site (observed, [O])

| build | function entry | the gate | body |
|---|---|---|---|
| 24A446 | `0xfffffff00b344324` (`pacibsp`, frame `0x40`) | **none** | runs directly |
| 24B156 | `0xfffffff00b38e84c` (`bti c`) | `0xfffffff00b38e84c`..`0xfffffff00b38e868` (8 insns) | at `0xfffffff00b38e86c` (`pacibsp`, frame `0x40`) |

### 24B156 gate -- `0xfffffff00b38e84c` (new)

```asm
0xfffffff00b38e84c  bti      c
0xfffffff00b38e850  mov      w8, #0x2d8            ; w8 = 0xE00002D8 (kIOReturnUnsupported-class)
0xfffffff00b38e854  movk     w8, #0xe000, lsl #16
0xfffffff00b38e858  mov      w9, #0xc0
0xfffffff00b38e85c  bic      w9, w9, w1            ; w9 = 0xC0 & ~w1
0xfffffff00b38e860  cbnz     w9, #0xfffffff00b38e86c   ; if (w1 & 0xC0) != 0xC0 -> run body
0xfffffff00b38e864  sub      w0, w8, #0x16         ; w0 = 0xE00002D8 - 0x16 = 0xE00002C2
0xfffffff00b38e868  ret
```

Meaning: the function now returns `kIOReturnBadArgument` (`0xE00002C2`) unless the
incoming 2nd argument `w1` has **bit 6 AND bit 7 both set** (`(w1 & 0xC0) == 0xC0`).
When the precondition holds, execution falls through into the original body.

### Body -- A `0xfffffff00b344324` vs B `0xfffffff00b38e86c` (observed identical)

```asm
        pacibsp
        sub sp, sp, #0x40
        stp x22, x21, [sp, #0x10]
        stp x20, x19, [sp, #0x20]
        stp x29, x30, [sp, #0x30]
        add x29, sp, #0x30
        ldr w20, [x0, #0x20]        ; state word
        and w19, w20, #0xf0
        cmp w19, #0x20
        b.ne  ...                    ; if (state & 0xf0)==0x20 -> return 0
        tbnz w20, #0x12, ...         ; (A: sets w8=0xE00002D8 in body; B: inherited from gate)
        ldr x8, [x0, #0xa8]          ; lock container
        cbz x8, ...
        mov x11, #0
        mrs x9, tpidr_el1
        ldr w12, [x9, #0x4f0]        ; current thread id (t8140 offset)
        add x13, x8, #8
        casa x11, x12, [x13]         ; try-lock {x8+8}
        cmp x11, #0
        b.ne ...
        ands w8, w1, #0x600          ; body additionally inspects w1 bits 9,10
        b.eq ...
        orr w1, w8, #1
        bl   #<+0xc68(A) / +0xc6c(B)>
        ...
        ldr w8, [x0, #0x88]          ; in-lock enter counter
        add w9, w8, #1
        str w9, [x0, #0x88]
        cbnz w8, ...
        ldrb w8, [x0, #0x22]         ; state byte bit5
        tbz w8, #5, ...
        ldr x3, [x0, #0x50]
        ldr x16, [x0]
        mov x17, x0
        movk x17, #0xcda1, lsl #48   ; self-PAC discriminator
        autda x16, x17
        ldr x8, [x16, #0x88]!        ; vtable slot +0x88
        mov w1, #0x32
        mov x2, #0
        movk x16, #0xf96b, lsl #48
        blraa x8, x16                ; PAC-protected virtual call
```

A normalized sequence diff (`mnemonic + operand`, branch targets rebased) over
the two bodies (140 insns each) reports the bodies as **equal** except:
branch-target byte offsets (a constant 8-instruction shift), `adrp/ldr` global
relocations, the `mov w8,#0x2d8 / movk w8,#0xe000` pair hoisted out of the A body
into the B gate, and `orr w8,w8,#1` (A) vs `add w8,w8,#1` (B) at the same site
(equivalent given the inherited constant). **No other body change exists.**

The field map matches the repo's KC-5 exactly: state word `x0+0x20`, state byte
bit5 `x0+0x22`, pointer `x0+0x50`, in-lock counter `x0+0x88`, lock container
`x0+0xa8` -> `{+0x8 lock}`, PAC vtable at `x0+0` (discriminator `0xcda1`, slot
`+0x88`), current-thread id at `[tpidr_el1+0x4f0]` (the repo printed `+0x4f8`
for T8150).

## 3. Reachability (observed, [O])

The function has **no reference of any kind** in either build. Five independent
methods, all **zero**:

* Direct-branch census, decoded from raw words (so a capstone desync cannot hide
  a caller): **0** `B`/`BL`/`B.cond`/`CBZ`/`TBZ` to `0xfffffff00b344324` (A) or
  to `0xfffffff00b38e84c` / `0xfffffff00b38e86c` (B). The only branch to the B
  body is the gate's own `cbnz w9` at `0xfffffff00b38e860`.
* Raw little-endian `u64` search of the whole image: **0**.
* Image-base-relative search, i.e. the correct encoding for this image (see
  below): **0**; also **0** across all 308 candidate bases (image base + every
  segment base + all 300 kext header VAs).
* `adrp`+`add` computation of those VAs anywhere in
  `__TEXT_EXEC`/`__TEXT`/`__PRELINK_TEXT`: **0**.
* `lab/kc/ptrref.code_reference_locations`, which unions all of the above plus
  32-bit relative forms: **0** for A entry and B gate; **1** for the B body (the
  gate's own `CBZ`).

The function is therefore neither directly called nor address-taken. It is not
reached through a KPI/BIND indirect table in this image either: 24A446 and
24B156 carry **no** `LC_DYLD_CHAINED_FIXUPS` and **no** `LC_DYLD_EXPORTS_TRIE`
(§3a), so there is no import/bind machinery at all. Static reachability on
T8140 is **nil**; uid-501 reachability is **[U]/unproven** and, absent a runtime
registration path, **not supported by any static evidence**.

### 3a. Why the earlier "fixup" negative was unsound, and the correct method [O]

`lab/kc/fixup_walk.py` is a silent no-op on this image family: it looks for
`LC_DYLD_CHAINED_FIXUPS = 0x80000035`, but (i) the real value is `0x80000034`,
and (ii) an enumeration of the load commands of all 300 fileset entries in both
builds shows only `LC_SYMTAB`, `LC_DYSYMTAB`, `LC_SEGMENT_64`, `LC_UUID`,
`LC_FUNCTION_STARTS`, `LC_ATOM_INFO`, `LC_BUILD_VERSION`, `LC_UNIXTHREAD` --
never a chained-fixups or export-trie command. These are classic prelinked
kernelcaches with a stripped core kernel (`nsyms=0`).

Data pointers are stored **PAC-signed, with the target held as an offset from a
base** in the low 48 bits, the signature in the top 16. Verified example:
`__DATA_CONST @0xfffffff007dcc018` holds `0x8011000003b67f14`; the low 48 bits
`0x3b67f14` plus the image base `0xfffffff007004000` equals `0xfffffff00ab6bf14`,
which disassembles to a real function (`bti c; ldr x1,[x1,#0x20]; ...`). A
count of `0x8011`-top words in `__DATA_CONST` decoding into `__TEXT_EXEC` gives
24355 slots; a 30-sample check lands on real function entries 30/30.

Consequence: for a target VA, the reference search must use the **offset**
`target - image_base`, not the raw VA. For the KC-5 entry that offset is
`0x4340324`; it occurs **0** times (any signature, any base). The negative
stands and is now sound.

## 4. Lab-novelty check (observed)

* `grep -rn "b38e84c|b38e86c|b38e668"` over `results/*.md`, `root16e/*.md`,
  `root16e/findings/*.md`, `findings/*.md`, `STATUS.md`: **no hits**.
* `results/16e_guard_diff_24A446_to_24B156.json`: **zero** occurrences of any
  `0xb38e...` VA -- the lab's guard shortlist does not contain this site.
* The miner receipt
  (`/private/var/folders/pk/svbtr4r914q3cry634c3p_v80000gn/T/opencode/kernel_oob_uaf_candidates.md`)
  recorded KC-5 as "NEW [I] -- not in the lab's guard shortlist"; this receipt
  turns that [I] into a target-specific [O] localization.

## 5. What this is -- and is not (attribution [I])

* **[O]** 24B156 adds a function-entry gate that requires `(w1 & 0xC0) == 0xC0`
  and otherwise returns `kIOReturnBadArgument`; 24A446 lacks it.
* **[O]** The guarded body is otherwise unchanged between the two builds.
* **[O]** **Unreachable on T8140.** No branch, pointer, `adrp`+`add`, relative,
  or base-relative reference of any kind exists to this function in either build
  (§3). Even if the gate guards against a state the body mishandles, no path on
  this device reaches it. That is what keeps this a clean negative, not a lead.
* **[I]** Class: a **missing precondition / hardening gate** on a flags argument
  to a PAC-dispatched method. It is **not** a demonstrated OOB or UAF. The body
  reads state at `x0+0x20`/`+0x22`, takes a try-lock at `x0+0xa8+8`, and makes a
  PAC virtual call at vtable `+0x88` with a hardcoded selector `0x32`. The gate
  restricts the **flags** `w1`, not the dispatch target.
* **[I]** CVE attribution: **not pinned**. The core kernel is stripped, so no lab
  symbol map names this function on t8140, and the repo's CVE bindings are [I]
  throughout. This site sits inside the lab's acknowledged unresolved
  core-kernel delta mass (`results/BUG_INVENTORY_2026-11-27.md` §C; the
  `wave2/wave3` kernel-delta passes). It is *not* the held IOSurface
  (CVE-2026-112477) or Mach-IPC (CVE-2026-112507/112474) sink, and it is *not*
  the held `_workq_exit` workqueue UAF (see
  `results/kernel_ownerslot_race_fix_16e_2026-12-13.md` and
  `results/cve_2026_112474_2026-11-11.md`).

## 6. Related results from the same session (for the record)

* **KC-6 (`workq_exit` +0x58 ownership CAS) = HELD, not new.** The repo's KC-6
  shape maps on t8140 to the already-held `_workq_exit` workqueue UAF
  (CVE-2026-112474 family). Details and the t8140 VAs:
  `results/kernel_ownerslot_race_fix_16e_2026-12-13.md`.
* **KC-9 (`AppleSARService` 80 rows) = alignment artifacts.** In
  `results/16e_guard_diff_24A446_to_24B156.json` the 80
  `com.apple.driver.AppleSARService` candidate rows pair functions of wildly
  different sizes (e.g. `nA=456` vs `nB=31`, `nA=99` vs `nB=665`), the signature
  of an index-drift cascade; only 14 rows have matching instruction counts, and
  every `added_guard` there is a plain null-check (`cbz`/`tbz`), i.e. DoS /
  hardening, not memory corruption. No dedicated lab finding triages this bundle.
* **KC-7 (core-kernel multiply-xor hash gate, const `0x7fb5d329728ea185`) = not
  portable to T8140.** The constant occurs **0** times as an 8-byte value and
  **0** times as its `movz`/`movk` immediate halves (`0x8e72`/`0xd329`/`0x7fb5`
  never appear; `0xa185` appears only as an unrelated 16-bit immediate) in either
  image. It is device-specific (T8150). Dismissed.

## 7. Next checks

1. Treat the site as **statically unreachable on T8140** (§3). The only
   remaining question is a **runtime-registered** entry: an index into the
   image's own `__PRELINK_INFO` (kext personality / IOKit matching) or a pointer
   written by an init routine into `__DATA`. No such slot exists today (the
   offset search covered every segment), so this is a watch item, not a lead.
2. If a later T8140 build (e.g. 27.3 `24C50*`) starts referencing
   `0xfffffff00b38e84c`, re-run `lab/kc/ptrref.py` and trace `w1` then; the flag
   provenance (`ands w8,w1,#0x600`, vtable slot `+0x88`, selector `0x32`) is
   already mapped.
3. Record for `results/BUG_INVENTORY_2026-11-27.md`: **clean negative** (an
   unreferenced core-kernel hardening gate; not a reachable OOB/UAF).

## 8. Provenance

* Lab images: `lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5`,
  `lab/kc/27.2.1/24B156__iPhone17,5/kernelcache.release.iPhone17,5` (both T8140,
  `--expect t8140`).
* Tools: `lab/kc/va_disasm.py`, `lab/kc/funcattr.py`, and the new
  `lab/kc/ptrref.py` (`code_reference_locations`). `lab/kc/fixup_walk.py` was
  tried first and found to be a no-op on this image family (§3a); `ptrref.py`
  supersedes it for reachability.
* The shape search and the normalized body diff were one-off capstone passes.
* Hint: `https://github.com/Kimi-2011/ios27-iosurface-uaf` branch `main` (KC-5 in
  `out/KERNEL-CHECKS-2.md` / `out/KERNEL-STRONG27.md`). Its addresses are
  iPhone18,2/T8150 and do not map here; only the shape was reused.
