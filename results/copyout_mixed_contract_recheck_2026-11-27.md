# Mixed-source caller-contract recheck — 24A446 versus 24B156

<!--
[INPUT]: the hash-pinned 24A446 and 24B156 kernelcaches, the mixed-source
        caller coordinates, and exact helper/callback instruction markers.
[OUTPUT]: records the helper-produced source and length fields that feed the
          mixed copyout rows and preserves their unresolved contracts.
[POS]: host-only evidence for an OPEN copyout residual. It does not establish
       a leak, kernel R/W, or an exploit primitive.
-->

Date: 2026-11-27  
Mode: host-only static analysis; no device operation  
Machine result: `results/copyout_mixed_contract_recheck_2026-11-27.json`  
Machine schema: `copyout-mixed-contract-recheck-v1`

## 1. Scope

This recheck follows the caller contracts that feed the alternate path of the
mixed-source copyout rows. It validates exact instructions in the pinned
24A446 and 24B156 kernelcaches. It does not resolve authenticated indirect
targets or infer their contracts.

| Build | Kernel SHA-256 | Complete-row verdict |
|---|---|---|
| 24A446 | `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71` | **OPEN** |
| 24B156 | `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4` | **OPEN** |

## 2. Internal helper paths

| Build | Helper | Observed output dataflow | Missing proof | Verdict |
|---|---|---|---|---|
| 24A446 | `0xfffffff00a70dbb8` | Clears the two output slots. Calls `0xfffffff00a7ab1dc`. Stores the returned object field at `+0x50` as the source output and the field at `+0x40` as the length-related output. | Returned-object ownership/lifetime and independent bounds for `+0x50` and `+0x40`. | **OPEN** |
| 24A446 | `0xfffffff00a7a62fc` | Clears the two output slots. Derives `x19` from `[x0,#0xc8]` when the flag permits. Uses three authenticated callbacks. Stores `x19` as the source and byte-swapped `[x19,#4]` as the length-related output. | Callback contracts, `x19` ownership/lifetime, and an independent bound for `[x19,#4]`. | **OPEN** |
| 24B156 | `0xfffffff00a7e9dc8` | Relocated counterpart of the preceding helper. It derives `x19`, uses three authenticated callbacks, and stores `x19` plus byte-swapped `[x19,#4]` into the caller’s output slots. | Same unresolved callback, ownership, lifetime, and length-bound questions. | **OPEN** |

The zeroed output slots prove only that the caller starts with null/zero
values. They do not prove that a successful helper result is non-null,
kernel-owned, live for the later copyout, or associated with a bounded length.

## 3.1 First-helper resolver narrowing on both builds

The first-helper resolver is present at `0xfffffff00a7ab1dc` on 24A446 and
`0xfffffff00a7eecb0` on 24B156. The function bodies each contain 119
instructions before the next function boundary, and their normalized
instruction shapes are identical. Both builds perform the same scoped
internal-record lookup. The path increments and releases the owning
reference, authenticates the object links, checks the record pointer against
the kernel object range, validates the backing-page metadata and record type,
checks the record's owner link, and searches the linked records using the
helper's selector values. The helper passes `-1`, `-1`, and an internal field
at `x0+0x540` to this lookup in both builds.

This is evidence against a direct caller-selected address at the resolver
boundary in either build. It does not prove the returned record's field
contract. The callers still read `record+0x50` as the copyout source and
`record+0x40` as the length-related value. The allocation size and lifetime
through the later copyout remain unresolved. The complete mixed-source row
therefore remains **OPEN** with zero candidates.

## 4. Authenticated-callback caller path

### 24A446

The caller at `0xfffffff00a74bf50` executes this relevant sequence:

```text
str   xzr, [sp, #0x40]
add   x1, sp, #0x40
blraa x8, x17
cbz   w0, <failure>
ldr   x22, [sp, #0x40]
ldr   w8, [x22, #4]
rev   w23, w8
mov   x0, x22
mov   x1, x23
bl    0xfffffff00a74c580
```

The caller checks only the callback status. It does not perform a post-callback
null check, object-size check, allocation-bound check, ownership check, type
check, or length clamp. The only proven numerical range for the forwarded
field is its 32-bit representation range:

```text
length = byte_swap_32(*(uint32_t *)(callback_object + 4))
0 <= length <= 0xffffffff
```

### 24B156

The relocated caller at `0xfffffff00a78f644` executes the equivalent sequence:

```text
str   xzr, [sp, #0x50]
add   x1, sp, #0x50
blraa x8, x17
cbz   w0, <failure>
ldr   x23, [sp, #0x50]
ldr   w8, [x23, #4]
rev   w24, w8
mov   x0, x23
mov   x1, x24
bl    0xfffffff00a78fbd0
```

The caller again checks only the callback status. It has no independent
object or length bound before entering the mixed function.

## 4.1 Mixed-callee branch split

The downstream mixed callee has the same branch shape on both builds. On
24A446, `0xfffffff00a74c5a4` rejects `x2 < 8`. If the callback source is
non-null and `x2 < x1`, execution falls through `0xfffffff00a74c5c0`,
byte-swaps the 32-bit length value, and copies a fixed eight-byte stack record.
That subpath is a scoped clean negative for a variable-length kernel source.

The alternate `x2 >= x1` path at `0xfffffff00a74c5f4` changes the copy length
to `x1`, changes the destination argument to `x3`, and calls `copyout` with the
callback object as the kernel source. The B156 counterpart at
`0xfffffff00a78fbf4` through `0xfffffff00a78fc4c` has the same normalized
shape. This narrows the residual to the alternate branch: `x1` is still the
byte-swapped 32-bit callback field, while the callback object allocation size,
lifetime, and source capacity remain unproven. This is a static contract gap,
not a confirmed kernel disclosure or R/W primitive.

## 5. Security boundary

The mixed callee later receives the callback/helper source as `E0` and the
decoded length-related value as `E1`. Its `E2 >= E1` condition is only an
inter-argument relation. It is not an independent allocation or buffer bound.

This receipt therefore records:

```text
source_ownership_proven: false
length_upper_bound_proven: false
row_verdict: OPEN
candidate_count: 0
```

The open status is not a positive vulnerability result. It means that the
static contract is incomplete. No kernel disclosure, kernel write, arbitrary
R/W, or exploit path was demonstrated. No device test is justified by this
receipt alone.

## 6. Required next evidence

Close this family only after a host-side proof establishes both:

1. the authenticated callback/helper result object is valid, live, and
   kernel-owned for the entire mixed call; and
2. the forwarded length field has an independent upper bound tied to the
   object or destination capacity.

Until then, retain all three helper paths and both authenticated-callback
callers in the later-investigation list.

## 7. Verification

- Both pinned kernelcache hashes matched.
- All helper and callback marker instructions matched exactly.
- The receipt was generated with `copyout_mixed_contract_recheck.py`.
- Candidate count: `0`.
- MiPhone was not contacted.
- No install, launch, reboot, pairing, update, restore, or firmware flash was
  performed.

