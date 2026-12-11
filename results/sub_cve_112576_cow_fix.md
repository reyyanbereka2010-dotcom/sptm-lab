# CVE-2026-112576 — copy-on-write fix localisation, 24A446 → 24B119

**Verdict: FOUND** — the iOS 27.0.1 → 27.2 kernel delta rewrites the copy-on-read
decision **on the vm_fault_enter page-fault path** (old function removed, new
function added, call sites swapped, flag-test logic changed), and separately
replaces the copy-on-write machinery for object copies (`vm_object_get_locked_copy` /
`vm_page_push_to_copy` family) including removal of the 27.0
`"External objects are not implemented for CoW"` panic in `vm_fault_page`.
Both sit on the app-reachable fault path. The only unprovable-from-binaries
part is separating the two components *per CVE* — stated explicitly in §6.

Date: 2026-11-27 · Scope: host-only static analysis of stripped kernelcaches.
No device run, no exploit construction.

## 0. Builds, oracles, tools

| Role | File | Identity |
|---|---|---|
| A (vulnerable) | `~/sptm-resources/lab/kc/kernel-24A446.decompressed` | 24A446 / Darwin 27.0.0 / xnu-13432.2.10~2 |
| B (fixed) | `~/sptm-resources/lab/kc/kernel-24B119.decompressed` | 24B119 / Darwin 27.2.0 / xnu-13432.42.3~28, sha256 `61b0a7e7…220974` |
| B' (cross-check) | `.analysis/27.2.1_24B156/kernel-24B156.decompressed` | 24B156 / 27.2.1, same xnu as B, sha256 `7963edd8…157cda4` |

**Naming oracles** (the stripped iOS core kernel has `nsyms=0`):
- macOS KDK 26.7.2 arm64e dSYM (`kernel.release.t8122`, 44,484 symbols) — same ISA,
  contains `_vm_fault_need_copy_on_read` @ `0xfffffe00073f42b0`,
  `_vm_object_get_locked_copy` @ `0xfffffe00073f8e0c`, `_vm_page_push_to_copy` @ `0xfffffe00073f8f08`;
- host `/System/Library/Kernels/kernel` (x86_64, macOS 27.2.0, xnu-13432.41.4~25, 24,399 symbols);
- `lab/kc/kernel-24A446.decompressed.symbols.json` (12,771 entry-point names) and
  `sysent_locate.py` for syscall→handler resolution on each build.

**Tools used** (all read-only; new tools written for this task live in `lab/kc/`):
`cow_region_align.py` (windowed true-boundary A↔B alignment: LCS on
mnemonic-multiset keys + masked-instruction similarity; `diff` mode),
`cow_maskdiff.py` (register+immediate-masked *shape* diff; global `find`;
`kdk` matcher against the named KDK kernel), `cow_name_pairs.py` (names anonymous
functions by the literals they materialise — `delta_string_fingerprint.KernelStrings`),
`cow_callers.py` (whole-image BL scan → caller function + caller strings),
`funcstarts.py`, `dis_va.py`, `sysent_locate.py`, `kernel_func_match.py`.

Method notes: kill relink noise by masking **both registers and immediates**
before counting a change; pair functions on true `LC_FUNCTION_STARTS` boundaries
(`bti c` also appears at in-function branch targets, so it must not be used as a
function separator); resolve each address *within its own build* — core-kernel
text moved by ≈ +0x40000 between A and B.

## 1. The VM/fault window delta

A-window `0xfffffff00a2ec000..0xfffffff00a370000` aligned against
B-window `0xfffffff00a32c000..0xfffffff00a3b2000`: **793 matched pairs, 46 with a
changed instruction shape; 24 B-only and 4 A-only functions** (of which most
B-only are *moved* functions — an exact mnemonic-key match exists in A, e.g.
B `0x33c03c` = A `0xa2fbc0c`, B `0x32c20c` = A `0xa2ebe04` (swapfile), B `0x372c5c`
= A `0xa2fbea4`). Names below are read from each function's own embedded
panic/os_log literals, or from the KDK structural match.

COW/fault-path changed pairs (all VAs are exact `LC_FUNCTION_STARTS` entries):

| Function (identity evidence) | A VA / insns | B VA / insns | Δ |
|---|---|---|---|
| `vm_object_update` — refs `vm_object_internal.h`, `vm_object_update: … from vm_fault_page()`, `memory_object.c` | `0xfffffff00a2f1118` / 1029 | `0xfffffff00a33151c` / 1157 | +128 insns, +19 bl, +24 br; gains inlined `vm_object_pl_req_begin/end` accounting and 1 call-pair into the new copy helpers |
| `vm_fault_enter` — refs `vm_fault.c`, `vm_fault_internal`, compressor-map message | `0xfffffff00a2f2c2c` / 3843 | `0xfffffff00a333230` / 3871 | +28; calls the new copy-on-read predicate **×2** + a new cleanup wrapper (A called the old predicate ×1) |
| `vm_fault_page` — refs `vm_fault_page(): unexpected error %d from vm_compressor_pager_get()`, and (A only) `External objects are not implemented for CoW` | `0xfffffff00a2f8c00` / 2440 | `0xfffffff00a339330` / 2203 | −237; CoW-external panic gone; calls new helpers ×2 |
| `vm_fault_copy` — refs `vm_fault_copy: unexpected error … vm_fault_page()` | `0xfffffff00a2fe098` / 904 | `0xfffffff00a33e81c` / 906 | +2 |
| `vm_fault_enter_prepare` — ref string `vm_fault_enter_prepare` | `0xfffffff00a2f7658` / 974 | `0xfffffff00a337d88` / 974 | **unchanged** (sim 1.0) |
| *(for contrast, not COW)* `kdp_lightweight_fault` (debugger), `vm_map_remap` (JIT downgrade), `vm_map_relocate`, `vm_object_upl_request`, `vm_object_iopl_request`, `vm_pageout` helper | — | — | see `lab/tmp_work/cow/name_pairs.txt` |

New / removed functions (verified by exact-key test across ALL 20,878 A and 20,903 B functions):

| Kind | A VA | B VA | Identity |
|---|---|---|---|
| **removed** | `0xfffffff00a2fb630` (50 insns, 1 caller: `vm_fault_enter` @ `0xa2f423c`) | — | old copy-on-read decision (KDK ratio 0.60) |
| **new** | — | `0xfffffff00a337720` (52) | = KDK `vm_fault_need_copy_on_read` (ratio 0.88; 2nd best 0.34); called ×2 from B `vm_fault_enter` (`0x333d74`, `0x334aa0`) |
| **new** | — | `0xfffffff00a33b9f4` (21) | unnamed cleanup wrapper (releases a copy, clears slot); called ×1 from B `vm_fault_enter` (`0x336940`) |
| **new** | — | `0xfffffff00a33c1ac` (63) | = KDK `vm_object_get_locked_copy` (**ratio 1.0000**, exact); callers: B `vm_object_update` `0x3320b0`, B `vm_fault_page` `0x33abd0` |
| **new** | — | `0xfffffff00a33c2a8` (236) | ≈ KDK `vm_page_push_to_copy` (ratio 0.60; 2nd best 0.25); callers: B `vm_object_update` `0x3320d0`, B `vm_fault_page` `0x33abe8` |

## 2. Primary candidate — copy-on-read decision rewritten on `vm_fault_enter`

### 2.1 The old decision function (A only), and its only call site

A `vm_fault_enter` @ `0xfffffff00a2f2c2c` calls it once, at `0xfffffff00a2f423c`:

```
0xfffffff00a2f4220:  mov   x9, #0xffdc00000000
0xfffffff00a2f4224:  movk  x9, #0xffff, lsl #48
0xfffffff00a2f4228:  add   x9, x9, x8, lsl #6
0xfffffff00a2f422c:  cmp   w8, #0
0xfffffff00a2f4230:  csel  x2, xzr, x9, eq          ; arg2 = PTE-ish value / 0
0xfffffff00a2f4234:  mov   x0, x19
0xfffffff00a2f4238:  mov   x1, x21
0xfffffff00a2f423c:  bl    #0xfffffff00a2fb630     ; OLD copy-on-read decision
0xfffffff00a2f4240:  cbz   w0, ...                  ; if no → skip
0xfffffff00a2f4244:  adrp  x9, #0xfffffff00adbc000 ; counter++ (vm_copied_on_read-style)
0xfffffff00a2f4248:  ldr   x8, [x9, #0xd38]
0xfffffff00a2f424c:  add   x8, x8, #1
0xfffffff00a2f4250:  str   x8, [x9, #0xd38]
```

The old decision function itself — **A `0xfffffff00a2fb630` (50 insns), deleted in B**:

```
0xfffffff00a2fb630:  bti   c
0xfffffff00a2fb634:  mov   x8, x0
0xfffffff00a2fb638:  mov   w0, #0
0xfffffff00a2fb63c:  cbz   x1, 0xfffffff00a2fb6ac      ; x1 == 0 → 0
0xfffffff00a2fb640:  cmp   x2, x1
0xfffffff00a2fb644:  b.eq  0xfffffff00a2fb6ac         ; x2 == x1 → 0
0xfffffff00a2fb648:  ldrb  w9, [x2, #0x75]
0xfffffff00a2fb64c:  mov   w10, #0x14
0xfffffff00a2fb650:  tst   w9, w10
0xfffffff00a2fb654:  b.ne  0xfffffff00a2fb6a8         ; [x2+0x75] & 0x14 → 0
0xfffffff00a2fb658:  ldrb  w9, [x2, #0xa8]
0xfffffff00a2fb65c:  tbnz  w9, #0, 0xfffffff00a2fb6a8 ; [x2+0xa8].bit0 SET → 0
        ... (privileged-check path; autda([obj+0x58]) vs global 0xfffffff00ad940b90;
             [obj+0xfa].bit2 test) ...
0xfffffff00a2fb688:  adrp  x8, #0xfffffff00ad40000
0xfffffff00a2fb68c:  ldr   w8, [x8, #0x8e0]           ; return (*(0xfffffff00ad408e0) != 0)
0xfffffff00a2fb690:  cmp   w8, #0
0xfffffff00a2fb694:  cset  w0, ne
0xfffffff00a2fb6a0:  autibsp
0xfffffff00a2fb6a4:  ret
```

### 2.2 The new decision function (B only) — `vm_fault_need_copy_on_read`

B `vm_fault_enter` @ `0xfffffff00a333230` calls it at **two** sites, e.g. `0xfffffff00a334aa0`:

```
0xfffffff00a334a84:  mov   x9, #0xffdc00000000
0xfffffff00a334a88:  movk  x9, #0xffff, lsl #48
0xfffffff00a334a8c:  add   x9, x9, x8, lsl #6
0xfffffff00a334a90:  cmp   w8, #0
0xfffffff00a334a94:  csel  x3, xzr, x9, eq          ; arg3 = same PTE-ish value
0xfffffff00a334a98:  mov   x0, x21
0xfffffff00a334a9c:  ldr   x2, [sp, #0xc8]
0xfffffff00a334aa0:  bl    #0xfffffff00a337720     ; NEW decision (vm_fault_need_copy_on_read)
0xfffffff00a334aa4:  cbz   w0, ...
0xfffffff00a334aa8:  adrp  x9, #0xfffffff00ae00000 ; counter++ (same pattern, B address)
0xfffffff00a334aac:  ldr   x8, [x9, #0xe18]
0xfffffff00a334ab0:  add   x8, x8, #1
0xfffffff00a334ab4:  str   x8, [x9, #0xe18]
```

The new decision function — **B `0xfffffff00a337720` (52 insns), absent from A**:

```
0xfffffff00a337720:  bti   c
0xfffffff00a337724:  mov   w8, #0
0xfffffff00a337728:  cbz   x2, 0xfffffff00a337760      ; x2 == 0 → 0
0xfffffff00a33772c:  cmp   x3, x2
0xfffffff00a337730:  b.eq  0xfffffff00a337760         ; x3 == x2 → 0
0xfffffff00a337734:  ldrb  w8, [x3, #0x75]
0xfffffff00a337738:  mov   w9, #0x14
0xfffffff00a33773c:  tst   w8, w9
0xfffffff00a337740:  b.ne  0xfffffff00a33775c         ; [x3+0x75] & 0x14 → 0
0xfffffff00a337744:  ldrb  w8, [x3, #0xa8]
0xfffffff00a337748:  tbz   w8, #0, 0xfffffff00a337768  ; bit0 CLEAR → full path (A: SET → 0)
0xfffffff00a33774c:  adrp  x8, #0xfffffff00add8000
0xfffffff00a337750:  add   x8, x8, #0xc50
0xfffffff00a337754:  cmp   x1, x8                       ; NEW: x1 == global sentinel 0xfffffff00add8c50
0xfffffff00a337758:  b.eq  0xfffffff00a337768         ;        → full path
0xfffffff00a33775c:  mov   w8, #0
0xfffffff00a337760:  mov   x0, x8
0xfffffff00a337764:  ret                           ; else 0
        ... full path: privileged check, autda([obj+0x58]) vs the same global, [obj+0xfa].bit2 ...
0xfffffff00a337790:  mov   w8, #1
        ... (epilogue) ...
0xfffffff00a3377a4:  ret                           ; returns 1 (A: returned *(0xfffffff00ad408e0) != 0)
```

**What the added check guards.** The 27.2 predicate changes which faults take a
copy-on-read of a page found in another object down the shadow chain, and makes
acceptance stricter: A routed `[obj+0xa8].bit0 == 1` objects straight to "no
copy" and let the positive answer depend on a *writable kernel global*
(`0xfffffff00ad408e0` in A); B instead accepts that class only when a pointer
argument equals a fixed kernel-global sentinel (`0xfffffff00add8c50` in B, the
same sentinel A's tail compares against `[obj+0x58]`) and returns an
unconditional 1 once the privileged/object checks pass. Net: the decision no
longer depends on a mutable global for the positive case, and a previously
rejected class is now re-examined behind the pointer-identity gate.

**Lineage (why this is the COW fix and not coincidence).** The KDK 26.7.2
function `_vm_fault_need_copy_on_read` @ `0xfffffe00073f42b0` shares the exact
guard chain (`cbz x2` → `cmp x3,x2` → `ldrb [x3,+flags]`/`tst #0x14`): masked
similarity **0.88 for B's new function vs 0.60 for A's old one** — the 27.2
build moved *toward* the canonical macOS shape. 24B156 (different file, same
xnu) contains the new function at `0xfffffff00a337720` (ratio 1.0) and does not
contain the old one (best match 0.65), so the swap is consistent across both
post-fix builds.

## 3. Secondary candidate — the locked-copy family and the removed CoW panic

B `vm_fault_page` @ `0xfffffff00a339330` (2203 insns) — a block absent from A's
`vm_fault_page` @ `0xfffffff00a2f8c00` (2440 insns):

```
0xfffffff00a33abc4:  sub   x1, x29, #0x60             ; out slot
0xfffffff00a33abc8:  mov   x0, x21                    ; object
0xfffffff00a33abd0:  bl    #0xfffffff00a33c1ac        ; vm_object_get_locked_copy(obj, &slot)
0xfffffff00a33abd4:  cbz   w0, 0xfffffff00a33ad28
0xfffffff00a33abe0:  add   x2, sp, #0xa0
0xfffffff00a33abe4:  mov   x0, x25                    ; page
0xfffffff00a33abe8:  bl    #0xfffffff00a33c2a8        ; vm_page_push_to_copy(page, arg1, &slot)
0xfffffff00a33abec:  cmp   w0, #2                      ; tri-state: 2 → special path
0xfffffff00a33abf0:  b.eq  0xfffffff00a33ac88
0xfffffff00a33abf4:  cmp   w0, #1
0xfffffff00a33abf8:  b.ne  0xfffffff00a33ad14          ; else → cleanup
```

In A's `vm_fault_page`, the corresponding region instead ended in an explicit
panic — the only xref of this string in the image, at `0xfffffff00a2fb214`
(A vm_fault_page +0x2614, source line `0xa5e` = 2654):

```
0xfffffff00a2fb1e4:  ldr   w8, [x21, #0x74]
0xfffffff00a2fb1e8:  ubfx  w8, w8, #0xc, #1           ; object flag bits
0xfffffff00a2fb1ec:  ldr   w9, [x20, #0x74]
0xfffffff00a2fb1f0:  ubfx  w9, w9, #0xc, #1
0xfffffff00a2fb1f4:  mov   w10, #0xa5e
0xfffffff00a2fb210:  adrp  x0, #0xfffffff00704e000
0xfffffff00a2fb214:  add   x0, x0, #0x668            ; "External objects are not implemented for CoW. %p %i %i %llx %llx @%s:%d"
0xfffffff00a2fb218:  stp   x20, x8, [sp]
0xfffffff00a2fb21c:  bl    #0xfffffff00aa6c4f8        ; panic()
```

The string `"External objects are not implemented for CoW"` **exists only in A** —
absent from 24B119 and from 24B156 (byte-search of both images). In B the fault
path handles the case through the copy helpers above. B's `vm_object_update`
additionally brackets its worked-on section with inlined
`vm_object_pl_req_begin/end` accounting (call sites `0xfffffff00a3315d8`
line 0x62e / `0xfffffff00a33272c` line 0x637, e.g.
`ldr w8,[x19,#0xe8]; add x8,#1; …; cmp x8, x9, asr #31; b.eq; … panic
"vm_object_pl_req_begin(%p): overflow"`). Note: that string also exists in A
(solely via `vm_object_upl_request` @ `0xa33ca04`), so the *string* is not new;
what is new is the pl_req accounting inside `vm_object_update` plus the helper
calls, i.e. changed object accounting on clean/copy section boundaries.

## 4. Checked and rejected

- **A `0xfffffff00a2ecac0` (867) ↔ B `0xfffffff00a32cec8` (866), "4 extra branches"** —
  NOT COW. Both sides sit in the **swapfile/compressor** block: neighbours reference
  `/private/var/vm/swapfile`, `low swap: failed to create swapfile`,
  `vm: initializing swap`; identity of the block verified by string fingerprints of
  the surrounding functions in both builds. Shape-diff (similarity 0.9763) shows exactly
  what the added branches do: B replaces A's per-object byte test
  `ldrb w10,[x23,#0x21c]; and w9,w9,w10; cmp w9,#1` with a read of a **global flags
  word** (`adrp …0xadfa000; ldr w9,[x9,#0x2fc]`), adds `cmp w8,#0; csel w8,wzr,w9,ne;
  cmp w8,#1; b.ne` gates, and moves a `ldr w8,[x28,#0x3dc]; cbnz` check — flag/eligibility
  gates in swapfile management. None of the operands are vm_object/vm_page fields and no
  copy/shadow structure is touched, so it is not the COW fix.
- `kdp_lightweight_fault` (`0xa2ff1dc`→`0x33f968`): kernel-debugger only, not
  app-reachable.
- `vm_map_remap` (`0xa30c7fc`→`0x34d02c`): JIT-entitlement downgrade logic; a real
  change but not the COW page machinery.
- Relink churn check: 793 pairs matched, only 46 shape-changed, and the large
  majority of the window (e.g. `vm_fault_enter_prepare`, `vm_page_*`) is bit-stable —
  the delta is not relink noise.

## 5. Reachability

**Yes — an app can reach the changed code.**

- The primary site is **`vm_fault_enter`**, executed on **every page fault** of
  every process. An app reaches a copy-on-read decision with an ordinary memory
  access to a mapping whose page is found down a shadow chain (COW mapping: e.g.
  a file/shared/anonymous region that has been copied — `fork`, or a second
  mapping of the same object). The setup syscalls exist on both builds:
  - `mmap` (197): A `0xfffffff00a7409ec` / B `0xfffffff00a783fc4`
  - `mprotect` (74): A `0xfffffff00a7418c8` / B `0xfffffff00a784ea0`
  - `fork` (2): A `0xfffffff00a740158` / B `0xfffffff00a783730`
  - `munmap` (75): A `0xfffffff00a741ad4` / B `0xfffffff00a7850ac`
  (resolved by `sysent_locate.py` on each build; handler = `0xfffffff007004000 + low32`).
  The fault itself arrives via the Mach VM fault trap path, not a BSD syscall.
- The secondary family (`vm_object_get_locked_copy` / `vm_page_push_to_copy`) is
  reached from the same fault path via `vm_fault_page`, and additionally from
  `vm_object_update` (memory_object-clean path; narrower reachability).

## 6. Verdict and limitations

**FOUND** — with two named, build-attributable components:

1. **Primary:** the copy-on-read decision on `vm_fault_enter` was rewritten
   (A `0xfffffff00a2fb630` removed → B `0xfffffff00a337720` = `vm_fault_need_copy_on_read`
   added, call sites swapped; flag-test semantics changed; instruction excerpts in §2).
2. **Secondary:** the locked-copy COW machinery (`vm_object_get_locked_copy`,
   `vm_page_push_to_copy`, cleanup wrapper `0x33b9f4`) added and wired into
   `vm_fault_page` / `vm_object_update`, replacing A's
   `"External objects are not implemented for CoW"` panic (excerpts in §3).

Limitations, stated plainly: the images are stripped, so the *names* are
structural matches (KDK ratios 1.00 / 0.88 / 0.60), not symbol claims; and which
of the two components corresponds specifically to CVE-2026-112576 versus a
sibling 27.2 VM CVE cannot be decided from binaries alone. What *is* decided:
these are the only COW-specific rewrites in the A→B delta, they sit on the
app-reachable fault path, and both match the advisory wording ("unexpected
changes to copy-on-write memory"; "improved handling of COW pages"). If a
further discriminator is needed, it must come from symbolicated XNU
13432.42.x sources (e.g. `vm_fault_need_copy_on_read`'s git history), not from
this image pair.

Artifacts: `lab/kc/cow_region_align.py`, `lab/kc/cow_maskdiff.py`,
`lab/kc/cow_name_pairs.py`, `lab/kc/cow_callers.py`, `lab/kc/cow_probe_strxref.py`;
raw data `lab/tmp_work/cow_region_pairs.json`, `lab/tmp_work/cow/name_pairs.txt`,
`lab/tmp_work/cow/shapediff_*.txt`, `lab/tmp_work/cow/kdk_matches.txt`,
`lab/tmp_work/cow/callers_B.txt`.
