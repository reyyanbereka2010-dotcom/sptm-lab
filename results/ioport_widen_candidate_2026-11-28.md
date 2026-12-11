# New candidate surface — in-place 8→16 widening of a user array (syscall layer, unnamed)

<!--
[INPUT]: lab/kc/syscall_index_scan.py hits re-read with the KDK name map;
         lab/kc/kernel-24A446.decompressed fn 0xfffffff00a78f1d4.
[OUTPUT]: this receipt — a straight-line-shaped kernel write candidate outside the closed
          lead list, with its exact safety condition and the one check that decides it.
[POS]: round-41 — the "other surface" the instruction asked for, found in the syscall layer.
-->

Date: 2026-11-28
Image: `lab/kc/kernel-24A446.decompressed`. No device operation.

## 1. The mechanism [O]

`fn 0xfffffff00a78f1d4` (unnamed; reachable from the BSD syscall/trap entry set):

```asm
0xa78f1fc  ldrb  w8, [x19, #0x444]      ; ABI flag (32-bit vs 64-bit caller)
0xa78f200  tbnz  w8, #2, 0xa78f21c      ; flag&4 set -> 64-bit path
0xa78f214  mov   w2, #5                 ; 32-bit path: element word = 5
0xa78f22c  mov   w2, #8                 ; 64-bit path: element word = 8
0xa78f240  bl    0xa75e7a4              ; lookup -> object (x24), data ptr -> x20
0xa78f26c  ldr   w8, [x19, #0x444]
0xa78f270  ands  w8, w8, #4
0xa78f274  lsr   w25, w8, #2            ; w25 = is64
0xa78f278  mov   w8, #3
0xa78f27c  cinc  x8, x8, ne             ; scale = 3 (32-bit) or 4 (64-bit)
0xa78f2a4  lsl   x2, x26, x8            ; length = arg3 << scale
0xa78f2ac  bl    copyin(arg2 -> x20, length)
0xa78f2dc  sub   x26, x26, #1           ; loop i = arg3-1 .. 0
0xa78f2e0  tbnz  w25, #0, skip          ; 64-bit callers skip the widening
0xa78f2e4  ldr   d0, [x20, x26, lsl #3] ; read 8 bytes at i*8
0xa78f2e8  ushll v0.2d, v0.2s, #0       ; widen two u32 -> two u64
0xa78f2ec  str   q0, [x20, x26, lsl #4] ; write 16 bytes at i*16
```

So for a 32-bit-ABI caller the kernel copies in `arg3 * 8` bytes and then rewrites the same
buffer as `arg3 * 16` bytes — an in-place widening that needs **twice** the copied length.
`arg3` is a user-supplied scalar, so this is a straight-line (non-race) code path.

## 2. Why it is not yet a finding

The write stays inside the buffer **iff** the object at `x20` has capacity `>= arg3 * 16`. That
capacity is decided by the lookup at `0xa75e7a4` (unnamed) and by how the object was allocated
for this call. Nothing in the shown window bounds `arg3` against the capacity; if the object is
sized from the *copied* length (`arg3*8`) the widening writes `arg3*8` bytes past the end.

That is exactly the shape of a fixable bug and exactly the shape of a correct implementation of
a 32→64 conversion — the capacity check decides which, and it is not in this function.

## 3. The one check that decides it

Read `0xa75e7a4` (the lookup) and its allocation: does the object's capacity derive from
`arg3 * 16`, from a fixed size, or from the copied length `arg3 * 8`?

- capacity `>= arg3*16` → safe conversion, no bug, record the negative;
- capacity fixed or `arg3*8` → **arbitrary kernel write of up to `arg3*8` bytes past the
  buffer**, straight-line, from any unprivileged caller that reaches this syscall.

## 4. State

Not registered, not claimed: `address_select_implemented` stays `[]`, no store has been driven.
This is the first candidate in several rounds whose safety condition is a single capacity
constant rather than a race, which is why it is worth the next read.
