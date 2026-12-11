<!--
[INPUT]: static disassembly of AGXG17P 0xfffffff0082aa038 (submit, vtable slot 17) and the 26.5 fix at 0xfffffff0082aeab4.
[OUTPUT]: exact semantics of the guarded stack-bitmap write and the proof that Apple bounds its two inputs.
[POS]: detail page for leads.md row 2 (AGX index guard); supersedes the "reachability only" framing of agx_002aa038_reachability.md.
-->

# AGX vtable slot 17 — the guarded stack-bitmap write, decoded

Target: iPhone 16e (`iPhone17,5`, `t8140`), iOS `26.4.1` / `23E254`.
Vulnerable site `0xfffffff0082aa038` (channel vtable `0xfffffff007d50f30` slot 17),
fixed in `26.5` / `23F77` at `0xfffffff0082aeab4`.


## What the vulnerable code does (23E254, ground truth)

The missing instruction in the earlier summary is `add x8, x10, x8` at `0x82aab28`.
Full sequence, verbatim bytes:

```
0x82aaad8  ldr  x8, [x20, #0x7a0]        ; x8   = descriptor = [queue+0x7a0]
0x82aaadc  ldr  w9, [x8, #0x5c]          ; w9   = descriptor[0x5c]
0x82aaae0  cbz  w9, 0x82aab3c            ; gate: skip the whole block when 0
0x82aaae4  ldr  w26, [x8, #0x10]         ; A    = descriptor[0x10]
0x82aaae8..0x82aab08  blraa vtab+0x768   ; w0   = R (accelerator vtable +0x768)
0x82aab0c  ldr  w8, [x23, #0xc]          ; B    = packet[0xc]
0x82aab10  madd w8, w0, w26, w8          ; idx  = R*A + B          (32-bit wrap)
0x82aab14  mov  w9, #1
0x82aab18  lsl  x9, x9, x8               ; bit  = 1 << (idx & 63)  (LSLV uses low 6 bits)
0x82aab1c  lsr  x8, x8, #3
0x82aab20  and  x8, x8, #0x1ffffff8      ; off  = (idx >> 3) & ~7
0x82aab24  add  x10, sp, #0x50
0x82aab28  add  x8, x10, x8              ; dst  = sp + 0x50 + off
0x82aab2c  ldr  x10, [x8]
0x82aab30  orr  x9, x9, x10
0x82aab34  str  x9, [x8]                 ; *dst |= bit
```

So the operation is a **single-bit set** (`OR` of one bit, read-modify-write) at

```
address = sp + 0x50 + ((idx >> 3) & 0x1ffffff8)
bit     = idx & 63
idx     = (R * A + B) mod 2^32
```

`sp + 0x50` is the 24-byte tail of a 32-byte local bitmap that the submit zeroes at
`0x82aaa80`/`0x82aaa84` with `stp q0, q0, [sp, #0x50]`. On the vulnerable build
there is no bound on `idx`, so `off` reaches `0x1ffffff8` (~512 MiB above `sp`).

### Identities

- `x20` = submit arg 1 = the `IOGPUCommandDescriptor *`; `x19` = submit arg 0 =
  the `AGXCLChannelSKSM` channel; `x0` at the vtable call is `[x19+0x10]` = the
  accelerator.
- `x23 = [x20+0x408]` = the packet ring, set at `0x82aa1ec` and never reloaded on
  the main path. `packet[0xc]` is written by the kernel itself at `0x82aa21c` from
  `[x20+0x144]`: **B = context_id.**
- `descriptor = [x20+0x7a0]`; the binder `0xfffffff008305570` sets
  `[chan + i*0x720 + 0x7a0] = [arg+0x440] + i*0x720 + 0xa0` (a kick-buffer allocator
  pool slot, allocated at `0xfffffff0082ac374` through `0xfffffff0082db8c0`).
  **A = descriptor[0x10].**

### Names, from the 26.5 assert strings (decisive)

The 26.5 failure branches call an assertion formatter whose string operands decode
to the exact field names:

```
0xfffffff007114964  virtual void AGXCLChannelSKSM::submitBuffer(IOGPUCommandDescriptor *)
0xfffffff0071149aa  ... submitBuffer: priority_type out of bounds (%u)            ; the A < 3 check
0xfffffff007114a00  ... submitBuffer: context_id is negative (%d)                 ; the B >= 0 check
0xfffffff007114a51  ... submitBuffer: context_id is out of range (%d)             ; the B < R check
0xfffffff007114aa6  ... submitBuffer: event_flag_idx out of bounds (priority_type=%u, context_id=%u)  ; the idx < 0xC0 check
```

So: **A = `priority_type`** (a `uint32` field of the `IOGPUCommandDescriptor`),
**B = `context_id`**, **idx = `event_flag_idx` = `priority_type * R + context_id`**.
`R` is the accelerator's per-priority context stride (vtable `+0x768`); the three
asserts bound `priority_type` to `{0,1,2}`, i.e. `idx` occupies a 3-row bitmap.
The `IOGPUCommandDescriptor` struct encoding is present in the image
(`^{IOGPUCommandDescriptor=^^?iAI^{IOGPU}...}`), so this is the app-facing
descriptor type, not an internal one.

`descriptor[0x10]` = `priority_type` is therefore the value to control. A dispatch
gate at `descriptor[0x5c]` (`cbz`) must be non-zero for the block to run.

### Why the fix *may* imply a large `priority_type` (weaker than first stated)

If `priority_type` were only the 3-value enum the top check enforces, a fix would
need a single `cmp #3`. 26.5 *also* checks `priority_type * R < 2^32` with an
explicit `umull` and a carry test on `context_id + priority_type*R`. Those checks are
pointless for a bounded small enum, which hinted `priority_type` can be a large
32-bit field. **But** the counter-evidence below shows the command-queue priority is
already validated, so this inference is not decisive.

## Counter-evidence (23E254): the queue priority is validated

`0xfffffff0082b4ef0` copies `[queue+0x450]` into `[queue+0x80c]` and, when it
changes, validates it:

```
0x82b4f98  ldr  w8, [x19, #0x80c]     ; w8 = command-queue priority
0x82b4f9c  cmp  w8, #5
0x82b4fa0  b.hi 0x82b4fe8             ; >5 -> assert
0x82b4fa4  mov  w9, #0x37            ; 0b110111
0x82b4fa8  lsr  w9, w9, w8
0x82b4fac  tbz  w9, #0, 0x82b4fe8     ; bit clear -> assert
0x82b4fe8  ... "Invalid priority level for CommandQueue %d"
```

So the allowed command-queue priorities are `{0,1,2,4,5}` (bit 3 is rejected). The
assert string `Invalid priority level for CommandQueue %d` is present **and
referenced in 23E254** (it is *not* a 26.5-only string).

This is in tension with "`priority_type` is a raw user field": the queue priority is
already clamped. If `descriptor+0x10` is exactly the queue priority, 26.5's own
`priority_type < 3` check would reject the *valid* priorities 4 and 5. Either
`descriptor+0x10` is a **mapped** value (6 queue priorities → 3 context-priority
types, matching the `Real Time / High / Default Priority` strings), or it is a
separate raw field. The writer of `descriptor+0x10` still has not been located, so
this stays open.

### Frame layout (why `idx` matters)

Submit prologue (`0x82aa038`): `sub sp, sp, #0x170`; `stp x20,x19,[sp,#0x150]`;
`stp x29,x30,[sp,#0x160]`. Bitmap base is `sp+0x50`, so:

| saved reg | stack offset | offset from bitmap | idx |
| --------- | ------------ | ------------------ | --- |
| x19       | `sp+0x150`   | `0x100`            | `0x800` |
| x29       | `sp+0x160`   | `0x110`            | `0x880` |
| x30 (ret) | `sp+0x168`   | `0x118`            | `0x8c0` |

With `R = 64`, `x30` at `idx 0x8c0` needs `A = 35, B = 0`; `x19` needs `A = 32, B = 0`.
`x30` is `pacibsp`-signed, so flipping bit 0 there is a PAC failure (panic). The
usable targets are the unsigned callee-saved slots (`x19`/`x29`).

## What the 26.5 fix adds (decisive)

`23F77` `0x82aeac0`–`0x82aeb18` inserts six checks before the same `OR`:

```
0x82aeac0  ldr  w25, [x8, #0x10]     ; A
0x82aeac4  cmp  w25, #3
0x82aeac8  b.hs <error>              ; A < 3
0x82aeacc  ldr  w23, [x23, #0xc]     ; B
0x82aead0  tbnz w23, #31, <error>    ; B >= 0
0x82aeaf8  cmp  w23, w0              ; w0 = R
0x82aeafc  b.hs <error>              ; B < R
0x82aeb00  umull x8, w25, w0
0x82aeb04  tst  x8, #-0x100000000
0x82aeb08  b.ne <error>              ; R*A < 2^32
0x82aeb0c  adds w8, w23, w8
0x82aeb10  b.hs <error>              ; no carry
0x82aeb14  cmp  w8, #0xc0
0x82aeb18  b.hs <error>              ; idx < 0xC0
```

Apple therefore treats **both** `A` and `B` as untrusted inputs to the stack index.
`A < 3` bounds `A` to `{0,1,2}`, and `idx < 0xC0` bounds the whole thing to the
192-bit bitmap (3·64), which is exactly the zeroed local.

## Established / not established

Establishes: the exact guarded operation (single-bit OR on the submit stack frame);
the two inputs by name — `A = priority_type`, `B = context_id`, `idx = event_flag_idx`
of `IOGPUCommandDescriptor`; the reachable offsets; and that 26.5 closes the index
with four named asserts, i.e. Apple's own model is that `priority_type` and
`context_id` can be out of range.

Does **not** establish: that an application can set `priority_type` out of range.
`context_id` is kernel-written from `[descriptor+0x144]`. The `priority_type` setter
has not been located, and 23E254 already validates the command-queue priority (see
Counter-evidence), which weakens the "raw user field" reading. This is the remaining
unknown and the only thing that separates this from a live primitive.

### Frame geometry correction (how far the write must reach)

The zeroed local at `sp+0x50` is **32 bytes** (`stp q0,q0` = 256 bits), not 192:
the intended bitmap is 192 bits (3 rows × 64), so `idx` in `[0xc0, 0x100)` still
lands inside the zeroed bytes. To touch the first saved register (`x19` at
`sp+0x150`, offset `0x100`) the index must reach `idx = 0x800`. With `R = 64` that
needs `priority_type ≈ 32`. A 3-value `priority_type` cannot get there; only a raw
large 32-bit value can. This is why the `priority_type` question is decisive.

## Blocker

`xcrun devicectl list devices` now lists the 16e as **available (paired)**, so the
device is reachable. However, any trigger of this bug is destructive (see below), so
no probe was run without an explicit operator go.

## Next action (single decisive step)

Locate the setter of `descriptor[0x10]` (`priority_type`) and decide whether it is a
6→3 mapped value or a raw 32-bit copy of user data. `descriptor = [queue + 0x7a0]`;
on 23E254 the binder `0xfffffff008305570` writes only the slot pointer, so the `+0x10`
writer is elsewhere. If it is a mapped 3-value field, the lead closes (23E254 not
exploitable; 26.5 is hardening). If it is a raw copy, the primitive is real: with
`R = 64`, `priority_type = 32, context_id = 0` → `event_flag_idx = 0x800` → single-bit
OR into the saved `x19` at `sp+0x150`.

## Verification is destructive — operator decision required

Any trigger sets a bit at `idx >= 0x100`, i.e. at or above `sp+0x70`, into the submit
frame's own locals, saved registers, or the caller frame. There is no non-destructive
way to observe the write: a "test" either lands in the zeroed bytes (no effect, proves
nothing) or corrupts a saved register (likely panic and reboot). The campaign charter
forbids unrequested reboot, so on-device confirmation needs an explicit operator go.

If `priority_type` is proven kernel-limited to `{0,1,2}`, the lead closes and
`AppleJPEGDriver` (`0x8d33fe4`, `0x8d3671c`) is the next app-openable bound fix.

## 2026-12-03 — field provenance resolved (lead weakens to hardening)

The two index terms do **not** come from a raw user field. Static tracing of
`23E254` `com.apple.AGXG17P` establishes where each lives:

**`descriptor` is a kernel-pool buffer, not a user mapping.**
The kick-buffer binder `0xfffffff008305570` sets the slot pointer per stream
`i` (`i∈{0..3}`, stride `0x720`):

```
0x8530640  add  x9, x20, x28            ; x20 = this (AGXCLChannelSKSU), x28 = i*0x720
0x853064c  ldr  x10, [x19, #0x440]      ; x19 = accelerator; +0x440 = kick-buffer pool base
0x8530650  add  x10, x28, x10
0x8530654  add  x10, x10, #0xa0
0x8530658  str  x10, [x9, #0x7a0]       ; [this+i*0x720+0x7a0] = descriptor
```

The pool at `[accelerator+0x440]` is allocated at `0xfffffff0082ac36c`:

```
0x82ac36c  ldr  x0, [x8, #0x568]        ; x8 = [this+0x10] = accelerator
0x82ac370  add  x1, x19, #0x448
0x82ac374  bl   #0xfffffff0082db8c0     ; pool allocator
0x82ac378  str  x0, [x19, #0x440]
```

`0xfffffff0082db8c0` is a kernel pool manager (per-slot refcount/busy maps at
`+0x17e8/+0x17f8/+0x17fc`, `IOLock` at `+0x1808`), returning kernel heap. **The
descriptor and its `+0x10` field (`priority_type`) are kernel-owned memory**, so
`priority_type` is not a raw user value; it is whatever the kernel writes there.

**`context_id` = a small pool-assigned index.**
`[this+0x144]` is initialised to `-1` in the constructors
(`0x8285c24`, `0x82861f0`, `0x82ab794`) and assigned from a free-list pop in
`0xfffffff00829dd54` (context acquire):

```
0x829de0c  ldr  w8, [x19, #0x48]         ; pool count
0x829de14  ldr  x9, [x19, #0x40]         ; pool array
0x829de18  sub  w10, w8, #1             ; pop
0x829de1c  str  w10, [x19, #0x48]
0x829de38  ldr  w24, [x10]               ; w24 = context index (returned to +0x144)
```

So `context_id` is an index `< pool_capacity`, not an app-chosen value.

**Read of the 26.5 guard.** With `priority_type` an enum the kernel maps from the
already-validated command-queue priority (`0x82b4f98`, allowed `{0,1,2,4,5}`) and
`context_id` a small pool index, the new checks
`umull` / `tst #-0x100000000` (`R*A < 2^32`) and `adds … b.hs` (add-carry) are
integer-overflow hardening of the index arithmetic, not a bound on an unbounded
input. The lead is therefore **deprioritized**: no app-controlled raw field was
found on the two index terms, and the remaining "app sets `priority_type` out of
range" path has no located writer.

Residual (not re-opened): whether some IOGPU/AGX submission path copies an
app value into the kernel kick buffer's `+0xb0` before validation. No such store
was found in the binder; `+0xb0` stores in `com.apple.AGXG17P` are
`0x82a6138`, `0x82a6c50`, `0x82a7174`, `0x82ab718`, `0x82c28e8` (none in the
kick-buffer builder body dumped at `0x85305570`).

