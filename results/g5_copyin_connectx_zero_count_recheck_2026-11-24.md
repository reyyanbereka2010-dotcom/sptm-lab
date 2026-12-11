<!--
[INPUT]: depends on the pinned 24A446 and 24C5037i kernelcaches, the G5
        copyin census, the BSD syscall table reconstruction, the fixed-zone
        size-class analysis, and the direct ARM64e traces for connectx and
        its record-conversion helpers.
[OUTPUT]: records one app-reachable connectx copyin path that allocates a
         zero-count internal data buffer and later uses a user-derived record
         count without a matching capacity check.
[POS]: host-only continuation receipt for the kern-rw write-side census. It
       preserves the lead as unresolved internal heap corruption and does not
       promote it to arbitrary kernel write or kernel read.
-->

# G5 `copyin` connectx zero-count allocation recheck — 2026-11-24

Date: 2026-11-24  
Target: iOS 27.0.1 / `24A446`, iPhone SE (3rd generation), A15  
Control: iOS 27.3 beta / `24C5037i` kernelcache  
Scope: host-only, read-only static analysis. No device action. No iOS image
was installed, flashed, restored, updated, or moved into recovery.

Status: **SUPERSEDED** by
`results/g5_copyin_connectx_zero_count_refutation_2026-11-27.md`. The earlier
`x0 = 0` premise was a register-provenance error. The exact branch is a clean
static negative for an allocation/copy/consumer size mismatch.

## 1. Core implementation

### Result

This pass found an **app-reachable static internal heap-overflow lead** in the
`connectx` syscall path. The exact path is:

```text
BSD slot 447 / connectx
    -> 0xfffffff00a7cf0f0
    -> zero-count wrapper allocation at 0xfffffff00a7cf488
    -> user-derived count at 0xfffffff00a7cf4d8
    -> converter copyin at 0xfffffff00a7cf4e4
```

The lead stays **open**. The static image shows a zero-size typed allocation
with no zero-size rejection, followed by a copy and in-place expansion whose
count comes from a separate request field. The destination remains an
authenticated kernel-owned pointer. This is not a demonstrated arbitrary
`kwrite`, arbitrary `kread`, or kernel-R/W primitive.

### Syscall reachability

The pinned 24A446 analyzer defines the BSD syscall table at
`0xfffffff007c252d0` with a 24-byte `sysent` stride. The fixup-decoded word at
`0xfffffff007c27cb8` points to `0xfffffff00a7cf0f0`:

```text
0xfffffff007c27cb8 - 0xfffffff007c252d0 = 0x29e8
0x29e8 / 24 = 447
```

The iPhoneOS SDK syscall map identifies slot `447` as `SYS_connectx`. The
function therefore has a direct syscall-table root in the 24A446 image. This
is a static app-facing entry proof, not a claim that every argument state is
reachable from an unprivileged process.

### Suspicious 24A446 branch

The enclosing function validates the request pointer and keeps the record
count in the range `1..0x400` before the final conversion branch. Immediately
before the suspicious allocation, the preceding internal call returns success
in `w0`; the code then executes:

```text
0xfffffff00a7cf47c:  mov  w2, #8
0xfffffff00a7cf480:  mov  x1, #0
0xfffffff00a7cf484:  mov  w3, #1
0xfffffff00a7cf488:  bl   0xfffffff00a75e7a4
```

The wrapper receives `x0 = 0` from that successful return. Its allocation
logic is:

```text
0xfffffff00a75e7a8:  cmp  w0, #0x400
0xfffffff00a75e7dc:  mov  x21, x0          ; x21 = 0
0xfffffff00a75e804:  lsl  w1, w21, #4     ; requested data size = 0
0xfffffff00a75e820:  mov  x3, #0
0xfffffff00a75e824:  bl   0xfffffff00a244988
```

The wrapper does not reject `x21 == 0`. It allocates a fixed `0x8004`-byte
wrapper object, stores the returned data pointer at the wrapper's first field,
and records the zero count at `wrapper + 0x10`. The caller checks whether the
wrapper and data pointer are non-null, but it does not check the data
allocation capacity against the later request count.

The same function then reaches the converter:

```text
0xfffffff00a7cf4ac:  ldr  x0, [x20, #0x20] ; user source pointer
0xfffffff00a7cf4bc:  mov  w1, #5          ; one mode
0xfffffff00a7cf4d4:  mov  w1, #8          ; alternate mode
0xfffffff00a7cf4d8:  ldr  w2, [x20, #0x28] ; request count, 1..0x400
0xfffffff00a7cf4dc:  mov  x3, x16        ; authenticated data pointer
0xfffffff00a7cf4e0:  mov  x4, x2
0xfffffff00a7cf4e4:  bl   0xfffffff00a75f638
```

The converter first calls the common `copyin` wrapper with a byte length of
`count * 8` for mode 5 or `count * 16` for mode 8. For mode 5 it then expands
each eight-byte record in place to a 16-byte record:

```text
0xfffffff00a75f6c8:  ldr  d0, [x19, x22, lsl #3]
0xfffffff00a75f6cc:  ushll v0.2d, v0.2s, #0
0xfffffff00a75f6d0:  str  q0, [x19, x22, lsl #4]
```

The converter caps the count at `0x400`, but it does not derive capacity from
the wrapper's stored zero count. The destination is not caller-selected: it is
loaded from the wrapper, authenticated with `autda`, and then passed in `x3`.

### Allocator behavior and fixed-zone evidence

The zero-size request reaches `0xfffffff00a244988`, the typed allocator
implementation used by the wrapper. Its size path rounds `x1 == 0` without an
explicit zero-size rejection and selects the type's default zone index. The
relevant instructions are:

```text
0xfffffff00a244a30:  add  x10, x1, #0x1f
0xfffffff00a244a34:  and  x10, x10, #0xffffffffffffffe0
0xfffffff00a244a3c:  csel x10, x1, x10, eq ; x10 remains 0 for flags=4
0xfffffff00a244a68:  cmp  x10, #0x10
0xfffffff00a244a70:  cmp  x10, #0x20
0xfffffff00a244a88:  umaddl x19, w9, w10, x11
0xfffffff00a244aa8:  bl   0xfffffff00a2b6a18
```

The allocator core returns an object from the selected zone or returns null;
it does not receive a caller-supplied kernel address. The 24A446 and 24C5037i
fixed-zone analyzers both map requested size `0` to the 16-byte bucket:

```text
TARGET size 0x0 -> bucket 16, unique signatures=3, signature zones=2
```

That result is a host model of fixed-zone metadata. It does not prove that a
particular runtime allocation returned non-null on MiPhone or that the object
was exactly 16 bytes in the tested allocator state. The missing runtime fact
is why this lead remains open instead of becoming a clean positive.

### Direct-caller comparison

The converter at `0xfffffff00a75f638` has three direct callers:

```text
0xfffffff00a7cf4e4  connectx branch; zero-count wrapper allocation
0xfffffff00a7d0454  normal send path
0xfffffff00a7d1e04  normal receive path
```

The two normal paths allocate or reuse storage with a count-derived capacity.
The send path validates `count <= 0x400`, calls the wrapper with
`x0 = count`, and passes the authenticated data pointer with the same count to
the converter. The receive path checks the object span and remaining capacity
against the requested count before calling the converter. Those two callers
are clean static negatives for an undersized internal destination at the exact
rows reviewed. The `connectx` branch is not closed by those callers.

### 24C5037i cross-version check

The same functions were matched in the 24C5037i kernelcache:

| 24A446 | 24C5037i | Match | Observation |
|---|---|---:|---|
| `a75e7a4` | `a880310` | 76 instructions, ratio `0.960526` | Same zero-size data allocation and no zero-count rejection |
| `a75f638` | `a8811a4` | 46 instructions, ratio `1.000000` | Exact normalized-body match; same copy and in-place expansion |
| `a7cf0f0` | `a8f1120` | 269 instructions, ratio `0.985130` | Same syscall branch and request-field use |

The 24C5037i branch repeats the mismatch:

```text
0xfffffff00a8f14ac:  mov  w2, #8
0xfffffff00a8f14b0:  mov  x1, #0
0xfffffff00a8f14b4:  mov  w3, #1
0xfffffff00a8f14b8:  bl   0xfffffff00a880310
...
0xfffffff00a8f1508:  ldr  w2, [x20, #0x28]
0xfffffff00a8f150c:  mov  x3, x16
0xfffffff00a8f1510:  mov  x4, x2
0xfffffff00a8f1514:  bl   0xfffffff00a8811a4
```

This is persistence evidence across the available 27.0.1 and 27.3 beta
kernelcaches. It does not make the 24A446 lead a device-verified positive.

## 2. Classification

```text
app-facing static root:     YES — connectx / BSD slot 447
zero-size allocation:       STATICALLY ACCEPTED; runtime non-null unresolved
later count:                USER-DERIVED, bounded to 1..0x400
destination:                INTERNAL, PAC-authenticated; not caller-selected
internal overflow:          OPEN STATIC LEAD
arbitrary kread:             NOT OBSERVED
arbitrary kwrite:            NOT OBSERVED
kernel R/W primitive:       NOT DEMONSTRATED
device result:               NONE — MiPhone unavailable
flash/update/restore:        NOT PERFORMED
```

This is not a clean negative. The exact missing oracle is whether the
zero-size typed allocation returns a non-null minimum-size object in the
runtime type/zone state and whether the subsequent converter call is reached
with a nonzero request count. It is also not a clean positive for arbitrary
kernel R/W because the destination is internal and no controlled corruption,
readback, or writeback was observed.

## 3. Taste self-check

- The direct syscall-table root is separated from a dynamic device result.
- The 16-byte fixed-zone result is labeled as host-model evidence.
- The converter's user source is separated from its internal destination.
- The internal overflow lead is kept open rather than being called a clean
  positive or a clean negative.
- No exploit payload, arbitrary address write, or kernel-read oracle was
  inferred from the static mismatch.
- The 24C5037i comparison was performed without installing or flashing it.

## 4. Suggestions for improvement

1. Keep this row in the open G5 residual set until a reachable, non-flashing
   device test can distinguish null-return rejection from a non-null minimum
   bucket.
2. If the device becomes available, use a crash-only size/capacity oracle for
   this exact `connectx` branch. Do not treat a generic syscall success or a
   panic without an overwrite/readback distinction as kread or kwrite.
3. Continue the remaining unresolved G5 `copyin` destinations, prioritizing
   rows whose indirect-dispatch root is app-facing. Preserve this row as open
   even if adjacent rows close.

