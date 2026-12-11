# G5 copyout canonicalized-table recheck — internal per-thread source (2026-11-23)

<!--
[INPUT]: depends on the pinned 24A446 decompressed kernelcache and the G5
        copyout call-site census.
[OUTPUT]: records the two copyout rows that the simple taint pass labeled
          `x0=imm` even though the source is a PAC-authenticated internal table.
[POS]: host-only source-provenance follow-up for the kern-rw read-side census.
       It closes a tool classification artifact, not the arbitrary-kread goal.
-->

Date: 2026-11-23  
Kernel: iOS 27.0.1 / `24A446`, `lab/kc/kernel-24A446.decompressed`  
Scope: host-only, read-only static analysis. No device action.

## Question

Do the two G5 `copyout` sites in function `0xfffffff00a791070` read from an
attacker-selected kernel address, or did the single-function taint pass
misclassify pointer canonicalization as an immediate source?

## Exact sites

```text
0xfffffff00a7917e8
0xfffffff00a791828
```

The first pass reported `x0=imm` because the ARM64e pointer-range guard ends
with `movk x0, #0xc8a2, lsl #48`. That instruction repairs the top bits of a
pointer after the range test; it does not create a standalone kernel address.

## Source and length provenance

The function obtains its state from the current thread/per-CPU area:

```text
x21 = tpidr_el1
x23 = x21 + 0x590
x24 = [x21 + 0x600]
x22 = ((sign_extend([x24]) >> 5) + carry)
x19 = x22 << 2                 ; copyout length
```

For both rows, the source base is loaded from `[x23 + 0xd0]`. The load is
authenticated with the `0x52bc` discriminator before use. The two source
expressions are:

```text
site 0xfffffff00a7917e8: x0 = authenticated_base + (x22 << 2)
site 0xfffffff00a791828: x0 = authenticated_base + ubfiz(x22, 3, 0x1f)
```

Each source is followed by the pointer-range guard and then `copyout`.
The destination is loaded from `[x24 + 0x10]` or `[x24 + 0x18]`; the source
pointer and copy length remain derived from the internal per-thread state. No
instruction in either branch takes a kernel address from the syscall or user
buffer arguments.

## Classification

Both exact rows are **clean static negatives for arbitrary kernel-source
selection**. They are internal-buffer copies with a PAC-authenticated base and
metadata-derived index/length. They do not provide `kread64(address)`.

The result does not prove the wider function safe for every caller or every
state of the internal buffers. It closes only the two exact `copyout` rows.
No device test was justified, and MiPhone was unavailable.

```text
exact rows reviewed: 2
arbitrary kread: NOT OBSERVED
arbitrary kwrite: NOT OBSERVED
device status: NOT CONTACTED; MiPhone unavailable
```

