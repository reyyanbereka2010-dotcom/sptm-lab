<!--
[INPUT]: depends on the pinned 24A446 kernelcache
        (lab/kc/kernel-24A446.decompressed), the 2026-11-24 recheck receipt
        (results/g5_copyin_connectx_zero_count_recheck_2026-11-24.md), the
        xnu-12377.121.6 syscalls.master prototype at
        sptm-resources/lab/tmp_work/, and the syscall_surface fixup decoder.
[OUTPUT]: refutes the zero-count-allocation premise of the 2026-11-24
          connectx recheck at the register level; classifies the exact
          branch as count-derived-safe; closes the last open internal
          heap-overflow lead in the G5 copyin census.
[POS]: host-only refutation receipt for the kern-rw write-side census. It
       converts the final open G5 copyin lead into a clean static negative
       and does not demonstrate any kernel R/W primitive.
-->

# G5 `copyin` connectx zero-count lead — REFUTED at the register level (2026-11-27)

Date: 2026-11-27
Target: iOS 27.0.1 / `24A446`, iPhone14,6 (A15)
Scope: host-only static re-analysis. No device action, no flash/update/restore.

## 1. Core implementation

### The real syscall prototype

The 2026-11-24 receipt worked from "the iPhoneOS SDK syscall map identifies
slot 447 as SYS_connectx" without a prototype. The xnu-12377.121.6
syscalls.master used to generate `JBApp/KFuzzSyscalls.h` (and confirmed by
the kernel table: `sy_call=0xfffffff00a7cf0f0`, `sy_narg=8`) gives the
actual ABI:

```c
447 AUE_CONNECT ALL { int connectx(int socket,
    const sa_endpoints_t *endpoints, sae_associd_t associd,
    unsigned int flags, const struct iovec *iov, unsigned int iovcnt,
    size_t *len, sae_connid_t *connid); }
```

uap layout (8 x 8-byte slots):

| slot | field |
|---|---|
| +0x00 | socket (fd) |
| +0x08 | endpoints (user ptr) |
| +0x10 | associd |
| +0x18 | flags |
| +0x20 | iov (user ptr) |
| +0x28 | iovcnt |
| +0x30 | len (must be non-null) |
| +0x38 | connid |

This maps every load in the suspicious branch:
`[uap+0x20]` = iov source, `[uap+0x28]` = iovcnt, `[uap+0x30]` = len.

### The 2026-11-24 premise, restated

The recheck claimed the wrapper `0xfffffff00a75e7a4` "receives `x0 = 0`
from that successful return", so the data allocation runs at `lsl w1, w21, #4`
with `x21 == 0` (a zero-size request mapped to the 16-byte bucket), while the
converter later copies `iovcnt * 8/16` bytes into it.

### Register trace — x0 at the wrapper call is iovcnt, not 0

The only branch into `0xfffffff00a7cf47c` (mode 8) and the fall-through at
`0xfffffff00a7cf310` (mode 5) both originate after:

```text
0xfffffff00a7cf2ec:  ldr  w0, [x20, #0x28]   ; x0 = iovcnt (zero-extended)
0xfffffff00a7cf2f0:  sub  w8, w0, #0x401
0xfffffff00a7cf2f4:  cmn  w8, #0x400
0xfffffff00a7cf2f8:  b.lo  #0xfffffff00a7cf318   ; EINVAL unless 1 <= iovcnt <= 0x400
0xfffffff00a7cf2fc:  ldr  x8, [x20, #0x30]       ; len must be non-null
0xfffffff00a7cf300:  cbz  x8, #0xfffffff00a7cf318
0xfffffff00a7cf304:  cbz  x21, #0xfffffff00a7cf310   ; x21 = proc
0xfffffff00a7cf308:  ldrb w8, [x21, #0x444]
0xfffffff00a7cf30c:  tbnz w8, #2, #0xfffffff00a7cf47c ; 64-bit proc -> mode 8
0xfffffff00a7cf310:  mov  w2, #5                       ; else mode 5
0xfffffff00a7cf314:  b    #0xfffffff00a7cf480
...
0xfffffff00a7cf47c:  mov  w2, #8
0xfffffff00a7cf480:  mov  x1, #0
0xfffffff00a7cf484:  mov  w3, #1
0xfffffff00a7cf488:  bl   #0xfffffff00a75e7a4          ; wrapper(x0 = iovcnt, ...)
```

No instruction between `0xa7cf2ec` and `0xa7cf488` writes `x0` (`cbz`,
`ldrb`, `tbnz`, `mov w2`, `mov x1`, `mov w3` do not). The `mov x1, #0` at
`0xa7cf480` sets the wrapper's SECOND argument, and the copyin at
`0xa7cf204/0xa7cf1dc` returned earlier on a path that does not reach `47c`.
`x0` at the call site is `iovcnt`.

### The wrapper allocates iovcnt * 16

```text
0xfffffff00a75e7dc:  mov  x21, x0        ; x21 = iovcnt
0xfffffff00a75e804:  lsl  w1, w21, #4    ; data allocation size = iovcnt * 16
```

The gate inside the wrapper (`cmp w0, #0x400; b.ls`) re-admits the same
range. There is no zero-size path: `iovcnt >= 1` by the caller's gate, so
the allocation is `16..0x4000` bytes, derived from the same field the
converter uses.

### The converter matches

`0xfffffff00a75f638` copies `count << 3` (mode 5) or `count << 4` (mode 8)
bytes from the user iov into the allocation
(`lsl x2, x22, x9`, `x9 = 3 + (mode == 8)`, then `bl 0xa3acec0` = copyin),
and the mode-5 expansion writes `count * 16` bytes total
(`str q0, [x19, x22, lsl #4]`, max index `count-1`): the full footprint is
exactly the allocation size on both modes.

### The consumer matches

`0xfffffff00a75edb8` walks `wrapper+0x10` 16-byte records through the
PAC-authenticated data pointer, sums `iov_len` at `record+8` with a sign-bit
and overflow check (returns `EINVAL`/`0x16` on a bad record), and never
reads `wrapper+0x18` (where the `x1 = 0` landed). The send-path caller
`0xfffffff00a7d0454` uses the same count-derived destination.

## 2. Classification

```text
allocation size:            iovcnt * 16   (count-derived, 16..0x4000)
converter copy footprint:   iovcnt * 16   (mode 8) / expanded to iovcnt * 16 (mode 5)
consumer walk:              iovcnt * 16   (16-byte records)
mismatch:                   NONE
2026-11-24 lead:            REFUTED — register-provenance misread
arbitrary kread:            NOT OBSERVED
arbitrary kwrite:           NOT OBSERVED
kernel R/W primitive:       NOT DEMONSTRATED
device result:              NONE — no device test was justified by a refuted premise
flash/update/restore:       NOT PERFORMED
```

The error mechanism of the 2026-11-24 receipt: the "x0 = 0" claim came from
attributing the copyin success return (or the `mov x1, #0`) to the wrapper's
first argument. The wrapper's first argument is `w0` loaded from
`[uap+0x28]` at `0xa7cf2ec` and never overwritten on the path to the call.
This is the third premise failure of this campaign's history
(`MADV_DONTNEED` never released a frame; `NumberOfTemporalLayers` never
carried a value; the connectx wrapper was never called with count 0).

## 3. Taste self-check

- The refutation is an exact register trace with byte-level instructions
  quoted, not a style argument.
- The prototype is pinned to the syscalls.master that generated the on-disk
  fuzz table, cross-checked against the kernel table's `sy_narg`.
- The three sizes (allocation, copy, walk) are shown from three independent
  functions.
- No device time was spent on a dead premise.

## 4. Suggestions for improvement

1. Mark the 2026-11-24 receipt superseded and move its row in
   `kern rw/KRW_CONTINUATION_2026-11-23.md` from "open" to "refuted".
2. The G5 copyin census now has zero open internal-heap-overflow leads;
   future write-side effort goes to new surfaces, not re-checks of this row.
3. The next untested app-reachable kernel surface per the 2026-11-27
   socksweep caveat: `sendmsg`/`recvmsg` ancillary-data parsing and the
   socket families the option sweep did not enumerate (raw IPv4/IPv6,
   PF_ROUTE, PF_SYSTEM, PF_NDRV).

