# G5 copyout definition-source recheck — no user-derived kernel source (2026-11-23)

<!--
[INPUT]: depends on the pinned 24A446 decompressed kernelcache and the G5
        copyout call-site census from lab/kc/alloc_undersize.py.
[OUTPUT]: records the exact x0-definition and apparent-immediate rows checked
          for a caller-selected kernel source.
[POS]: host-only source-provenance follow-up for the kern-rw read-side census.
       It does not close unresolved allocator or indirect-call data flow.
-->

Date: 2026-11-23  
Kernel: iOS 27.0.1 / `24A446`, `lab/kc/kernel-24A446.decompressed`  
Scope: host-only, read-only static analysis. No device action.

## Question

Do the 23 `x0=def` rows or the three `x0=imm` rows in the G5 `copyout` census
pass a caller-selected kernel address to `copyout`?

## Exact rows

```text
x0=def:
  a20ed28 a30b69c a30b7b0 a402614 a469588 a502138 a52c3ec a5372ac
  a53c150 a544a3c a680850 a6a0c48 a6ff718 a6ff748 a7350a8 a735100
  a750860 a768714 a7739d0 a7917a8 a791f14 a7d25b4 a7dcd0c

x0=imm:
  a20ed14 a7917e8 a791828
```

The addresses are static 24A446 VAs with the common `0xfffffff00...` prefix.
The three `x0=imm` rows are included because the simple tracer can report an
immediate after a pointer canonicalization or a prior internal definition.

## Source classes

The exact rows fall into four source classes:

| Source class | Rows | Evidence |
|---|---:|---|
| Null source | 3 | `a30b69c`, `a30b7b0`, and `a7917a8` set `x0` to zero before `copyout`. |
| Static/global source | 7 | `a6ff718`, `a6ff748`, `a7350a8`, `a735100`, `a768714`, `a7739d0`, and `a7dcd0c` use kernel text/data addresses or a kernel-global ring base. |
| Bounded internal ring/table source | 5 | `a402614`, `a680850`, `a6a0c48`, `a7917e8`, and `a791828` use kernel-global or per-thread bases with checked spans, PAC authentication, or metadata-derived indices. |
| Kernel object/helper source | 11 | `a20ed14`, `a20ed28`, `a469588`, `a502138`, `a52c3ec`, `a5372ac`, `a53c150`, `a544a3c`, `a750860`, `a791f14`, and `a7d25b4` use an internal object, helper result, or validated record. Their copies use fixed lengths or a length checked against the internal span. |

No row takes the `copyout` source from a raw user pointer or from a caller
argument that is treated as a kernel address. User-derived values in the
reviewed rows are destinations, counts, selectors, or record fields; they are
not source addresses.

## Classification

The 26 exact rows are **clean static negatives for caller-selected kernel
source selection**. This is not a full negative for the 550-site census. The
remaining `x0=clobber/undef`, `x0=mem`, unresolved allocator, and indirect-call
rows require separate provenance work.

The result does not establish `kread64(address)`, and no device test was
justified. MiPhone was unavailable.

```text
exact rows reviewed: 26
arbitrary kread: NOT OBSERVED
arbitrary kwrite: NOT OBSERVED
device status: NOT CONTACTED; MiPhone unavailable
```

