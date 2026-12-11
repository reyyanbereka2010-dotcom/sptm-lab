# arm64e symbol transfer onto the iOS core kernel (24A446 / 24B119)

<!--
[INPUT]: /System/Library/Kernels/kernel.release.t8142 (host macOS 27.2.1 arm64e
         kernel, 6014 nlist symbols inside __TEXT_EXEC); the pinned iOS images
         lab/kc/kernel-24A446.decompressed and kernel-24B119.decompressed;
         lab/kc/mac_kernel_diff.py (segment + function-start parsing);
         lab/kc/cross_branch_patch_match.py (A->B function pairing).
[OUTPUT]: lab/kc/sym_transfer_macos.py, lab/kc/named_delta_report.py, and the
          generated maps lab/tmp_work/sym_map_24A446.json /
          sym_map_24B119.json (1103 / 1135 named functions).
[POS]: removes the "stripped core kernel" blocker for exported API functions
       only. It names copy endpoints and allocators; it does not name changed
       functions, so it does not localize CVE-2026-112606.
-->

Date: 2026-11-27
Target: `iPhone14,6`, iOS 27.0.1 `24A446`; comparison build 27.2 `24B119`

## 1. What was missing and what was found

Every earlier artifact names the same blocker: `com.apple.kernel` is stripped
(`nsyms=0`), and the KDK `kernel.release.t*.dSYM` bundles extracted on this
machine carry an **empty** `Contents/Resources/DWARF` directory (verified: 0 B),
so the DWARF route yields nothing.

New source found on the host: `/System/Library/Kernels/kernel.release.t8142` —
the running macOS 27.2.1 kernel (`xnu-13432.41.4~25`, arm64e) — keeps an nlist:
**6,014 symbols inside `__TEXT_EXEC` `[0xfffffe0007328000, 0xfffffe0007d28000)`**
(`/System/Library/Kernels/kernel` itself is x86_64-only and was not used).

## 2. Method

`lab/kc/sym_transfer_macos.py`:

1. Parse the macOS kernel's `LC_SEGMENT_64` table, take `__TEXT_EXEC`.
2. Symbol boundaries: each nlist address extends to the next nlist address in
   that segment (span capped at 0x8000).
3. Key each function by its **mnemonic multiset** (`mac_kernel_diff.mnem_hist`),
   the same key used by the A↔B pairing, so keys are comparable across images.
4. Transfer a name only when the key is **unique** on the macOS side, or when an
   operand-shape similarity check resolves an ambiguous key with a ≥0.90 score
   and ≥0.02 margin over the runner-up.
5. Mask immediates (`0x…` and `#…`) in the shape string; registers are kept,
   because they are stable for the same source and compiler family and make the
   shape highly specific.

The iOS side reuses `mac_kernel_diff.build()` (fileset entry `com.apple.kernel`,
`__TEXT_EXEC`, `LC_FUNCTION_STARTS`).

## 3. Yield

```text
mac : 6014 nlist syms in text, 4339 functions keyed, 2813 unique keys
iOS : 24A446 20816 functions -> 1103 named (5.3%), 18 shape-resolved
      24B119 20841 functions -> 1135 named (5.4%), 18 shape-resolved
```

Names that land on more than one iOS function (probable clones or false
positives): 64 of 955 distinct names on A.

Coverage is **exported API surface**, not the whole kernel: `copyin`,
`copyout`, `kalloc_data`, `kalloc_type_impl`, `vm_map_copyout`, `mach_vm_map`,
`task_deallocate`, `vm_map_wire`, `kfree_type_impl` are now addressable by name
on both builds.

## 4. Validation

Two independent checks:

**Instruction-level spot checks** (`lab/kc/va_disasm.py`):

```asm
; 0xfffffff00a244f44  -> kalloc_type_impl
mov  w9, #0x1000 ; movk w9, #0xd, lsl #16   ; 0xd0001000 = kalloc_type flag word
ldr  x8, [x0] ; and w10, w1, #7             ; zone index from the type descriptor
mrs  x11, tpidr_el1                         ; per-CPU zone cache

; 0xfffffff00a3109f8  -> vm_map_copyout
cbz  x2, 0xfffffff00a310a0c                 ; NULL map_copy check
ldr  x3, [x2, #0x20] ; mov w4, #1
b    0xfffffff00a30ac28                     ; tail call into the internal worker
```

Both bodies match the named function's contract; the kalloc-type flag constant
is the decisive one (it is a build-wide constant, not a guess).

**Cross-build agreement is not measurable the obvious way**: of the 426 changed
A→B pairs, **0 have an A-side name**, so the "same name on both sides" test has
no population. That is a consequence of the method — a changed function's
mnemonic multiset differs from its counterpart by definition, and only 5% of the
kernel is named — not evidence of disagreement. The honest reading: the map is
validated per-function by shape and constants, not by a broad statistical test.

## 5. Consequence for CVE-2026-112606

The map names **stable** functions. The 426 changed core-kernel pairs — the
population that contains a type-confusion fix — are entirely unnamed, so this
route cannot localize 112606 either:

```text
$ ~/pwnenv/bin/python lab/kc/named_delta_report.py
named pairs: 0, agree 0 (0.0%), disagree 0
changed pairs: 426, changed pairs with an A-side name: 0
named changed touching a copy endpoint: 0 []
named changed with a type-ish name: 0 []
```

The reason is structural, not incidental: naming requires an exact mnemonic-
multiset match against macOS, and a fixed bug is exactly the thing whose
instruction mix stops matching. Localizing 112606 needs *iOS-side* names for
changed code — i.e. symbols for 24A446 itself, which no Apple artifact provides.

## 6. Reachability question (the actual blocker)

An `address_select` backend needs a reachable path where a caller-controlled
value becomes the *address* argument of a copy endpoint. The symbol map now
names those endpoints (`copyin`/`copyout`/`uiomove`/`vm_map_copyout`), so the
question is answerable in principle: walk callers of those functions from the 21
app-openable user-client dispatch tables and require the source/destination
register to derive from the external-method input struct.

That walk does not exist in this repo, and the app-openable audit
(`results/openable_uc_audit_2026-11-25.md`) already found that every candidate
site it reached validated the input buffer length against a fixed constant. So
the endpoint naming does not by itself create the path.

## 7. Verdict

- **Achieved**: the first symbol map for the iOS core kernel in this repo that is
  derived from a real arm64e nlist rather than DWARF or strings — 1103 addresses
  on 24A446, 1135 on 24B119, reproducible in ~8 s.
- **Not achieved**: `kread`/`kwrite` remain `NONE`; `address_select` is still
  absent; `read64`/`write64` still return `E_NOSYS` (exit 3).
- **112606 stays unlocalized**; this pass proves the binary-only route cannot
  reach changed functions, which is a stronger statement than the previous
  "blocked on symbols" — it now has a measured reason.

## 8. Reproduce

```sh
~/pwnenv/bin/python lab/kc/sym_transfer_macos.py \
    --mac /System/Library/Kernels/kernel.release.t8142 \
    --ios lab/kc/kernel-24A446.decompressed --json lab/tmp_work/sym_map_24A446.json
~/pwnenv/bin/python lab/kc/sym_transfer_macos.py \
    --mac /System/Library/Kernels/kernel.release.t8142 \
    --ios lab/kc/kernel-24B119.decompressed --json lab/tmp_work/sym_map_24B119.json
~/pwnenv/bin/python lab/kc/named_delta_report.py \
    --json lab/tmp_work/named_delta_24A446_24B119.json
```
