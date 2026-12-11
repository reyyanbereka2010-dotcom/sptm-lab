<!--
[INPUT]: depends on the pinned 24A446 decompressed kernelcache, the G5
        copyout census, the chained-fixup reference scanner, the ARM64e
        branch scan, and matched-body checks in 24B119 and 24C5037i.
[OUTPUT]: records the build-scoped reachability result for the exact
          0xfffffff00a7ea1fc copyout row.
[POS]: host-only reachability receipt. It separates an unreachable helper
      body from the bounded helper that the adjacent wrapper actually calls.
-->

# G5 copyout a7ea1fc reachability recheck — 24A446 — 2026-11-24

## 1. Core implementation

This is a host-only ARM64e reachability recheck for the exact
0xfffffff00a7ea1fc copyout row in the function beginning at
0xfffffff00a7ea1c0. The pinned image is 24A446, the iOS 27.0.1 build.
MiPhone was unavailable. No device action or iOS image operation was
performed.

The containing function has this contract:

1. It clamps the requested length x2 against the object field at x0+0x18
   and stores the clamped value back into that field.
2. It loads the source pointer from x0+0x10.
3. It compares the object field at x0+0x20 with a fixed kernel object.
4. On the non-matching branch, it moves the destination argument into x0,
   the loaded source into x1, and tail-branches at the exact row
   0xfffffff00a7ea1fc to the normal user-destination validator
   0xfffffff00a3ada3c.
5. On the matching branch, it checks source-plus-length overflow and calls
   the internal kernel memcpy at 0xfffffff00aa84d30.

The copy routine is therefore a real copyout-shaped operation if an external
caller supplies x0, x1, and x2. The reachability question must be answered
before treating the incoming source field as a kernel-R/W primitive.

### Complete 24A446 reference result

The exact function entry at 0xfffffff00a7ea1c0 has:

| Reference class | Result |
|---|---:|
| Direct bl or tail-branch callers to the function entry | 0 |
| Chained-fixup data pointers to the function entry | 0 |
| Literal-pool words equal to the function entry | 0 |
| PC-relative adrp/add references forming the entry address | 0 |

The row address 0xfffffff00a7ea1fc is a branch instruction inside this
unreferenced function. The branch target is 0xfffffff00a3ada3c, which is the
normal copyout validator and has many unrelated callers. Those callers do
not imply that the enclosing a7ea1c0 function is reachable.

The adjacent function beginning at 0xfffffff00a7ea1b4 is also unreferenced.
Its three instructions are:

    bti c
    mov x3, x2
    b 0xfffffff00a7c3c98

This is a separate wrapper for the bounded helper at 0xfffffff00a7c3c98.
It does not fall through into 0xfffffff00a7ea1c0, and its branch at
0xfffffff00a7ea1bc is not a caller of the a7ea1fc row.

### Newer-build comparison

The first 32 bytes of the 24A446 a7ea1c0 body have byte-signature matches at
two locations in each newer pinned image:

| Build | Signature locations | Reference result |
|---|---|---|
| 24B119 | 0xfffffff00a809fdc and 0xfffffff00a82dd98 | the first copy has one l2tp authenticated-import slot; the second has none |
| 24C5037i | 0xfffffff00a8e8530 and 0xfffffff00a90c2fc | the first copy has one l2tp authenticated-import slot; the second has none |

Those newer-image references are not 24A446 callers. They establish only
that a later image contains a related body with a different import layout.
They do not create a 24A446 uid-501 route and do not justify a device claim
on the iOS 27.0.1 phone.

## 2. Open residuals

This receipt closes the exact 24A446 app-facing reachability question for
0xfffffff00a7ea1fc. It does not close:

* the hypothetical external ABI contract if a future image or runtime
  registration calls the helper directly;
* the 24B119 or 24C5037i l2tp import path;
* the remaining unresolved G5 copyout provenance rows.

No device receipt is claimed. Unknown provenance in the other rows remains
open.

## 3. Verdict

The exact 0xfffffff00a7ea1fc row is a clean host-only negative for an
app-facing 24A446 trigger: no in-image branch, fixup, literal, or
PC-relative reference reaches its containing function. The nearby wrapper
that is referenced by the reviewed copyout family calls 0xfffffff00a7c3c98,
not this function.

This closes reachability for the pinned iOS 27.0.1 image. It does not claim
that the hypothetical function body would be safe under an invented caller,
and it does not establish arbitrary kread or kwrite.

The standing kernel-R/W status remains:

    kread backend: NONE
    kwrite backend: NONE

## 4. Taste self-check

- The branch target is not confused with the containing function.
- Zero references are treated as a build-scoped reachability result, not as
  proof that the hypothetical copy routine is memory-safe.
- The later-build l2tp references are separated from 24A446 evidence.
- No device result is inferred from host-only static analysis.
- The remaining 513 G5 provenance rows stay open.

## 5. Suggestions for improvement

1. Re-open this exact row only if a 24A446 runtime registration or external
   caller is recovered.
2. Keep the later-build l2tp copy separate from the iOS 27.0.1 ledger.
3. Continue the 513-row G5 partition by callback and descriptor contract.

