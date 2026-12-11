<!--
[INPUT]: the hash-pinned 24A446 and 24B156 kernelcaches, the generated
        copyout residual row list, and the direct ARM64e traces for one
        non-stack-moved `mov x2, x22` pair.
[OUTPUT]: records the exact record-count-to-copy-length relation and the
          build-matched source-capacity proof for the reviewed copyout.
[POS]: host-only clean-negative receipt. It does not claim an over-read,
       disclosure, arbitrary kernel read, or arbitrary kernel write.
-->

# Copyout object-derived length contract — clean recheck (2026-11-27)

Date: 2026-11-27  
Target: iOS 27.0.1 build `24A446`  
Comparison: iOS 27.2.1 build `24B156`  
Mode: host-only static analysis; no device operation

## 1. Scope

This receipt reviews one A446/B156 residual pair whose analyzer description is
`mov x2, x22` and whose source is stack-derived. It does not close other
`mov`, `csel`, moved-stack, or undecidable-length rows.

## 2. Observed local contract

Both builds have the same broad structure:

1. Reserve a large local stack frame.
2. Build records in a stack buffer beginning at a fixed frame offset.
3. Check the remaining local span before each record write.
4. Copy the stack buffer to the caller destination using the value in `x22` as
   the final length argument.

The local record loop checks the remaining span before each fixed-size record
write. This supports a bounded local construction with a capacity of `0x7d0`
bytes for the reviewed source area.

The initial review treated `x22` as an incoming register-derived length. The
full function disassembly disproves that interpretation. Both builds overwrite
`x22` locally before the record loop:

1. Load the record count `n` into `w23`.
2. Compute `w8 = 5*n` with `add w8, w23, w23, lsl #2`.
3. Insert that value at bit 3 into an initial value of 4 with
   `bfi w9, w8, #3, #0x1d`. The resulting `x22` is `40*n + 4`.
4. Shift `w8` left by 3 and require `40*n < 0x7d0` with `cmp`/`b.lo`.

The source starts at `sp + 0x18`. The function stores the four-byte count at
that offset, starts records at `sp + 0x1c`, and writes each record in `0x28`
bytes. The loop checks the remaining source span before every record write and
stops after the bounded count `n`. The final copyout therefore uses
`length = 4 + n*0x28`, exactly the initialized source prefix. The strict
`40*n < 0x7d0` check also keeps the final length below the `0x7d0` source
capacity. The A446 and B156 instruction sequences are structurally identical
after relocation.

## 2.1 Caller trace

The artifact-keyed caller scan found one direct kernel-internal caller for the
reviewed function on each build. At the call edge, the caller sets the ordinary
object/context arguments. The caller does not control the final copy length:
the callee overwrites `x22` from its own record count before the copyout. The
A446 and B156 caller layouts are structurally equivalent around this edge.

This closes the specific source-capacity question for the reviewed pair. It
does not close other copyout residuals or establish any kernel R/W primitive.

## 3. Verdict

| Scope | Result |
|---|---|
| Local record writes | Bounded by the checked local span |
| Source initialization | Four-byte count plus at most `n` complete `0x28`-byte records |
| Final copy length | `4 + n*0x28`, with `n*0x28 < 0x7d0` |
| Confirmed over-read or disclosure | Not demonstrated |
| Arbitrary kernel read/write | Not demonstrated |
| Complete row | **CLEAN STATIC NEGATIVE** |

This is a clean negative for the reviewed source-capacity contract. The earlier
open classification came from treating `x22` as caller-provided. The complete
callee trace shows that `x22` is a locally derived, count-based length tied to
the initialized stack span.

## 4. Closure boundary

No additional evidence is required for this exact A446/B156 pair. The generated
residual counters remain unchanged by design; they retain the exhaustive row
accounting and must not be read as evidence that this reviewed pair is still
open. Other moved-stack, undecidable-length, mixed-source, and indirect-source
rows remain separate investigation items.

No device test is justified by this host-only clean negative.

No install, launch, reboot, restore, update, or firmware operation was
performed.

