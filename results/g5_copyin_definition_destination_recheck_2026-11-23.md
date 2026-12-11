# G5 copyin definition-destination recheck — no attacker-selected destination (2026-11-23)

<!--
[INPUT]: depends on the pinned 24A446 decompressed kernelcache, the G5
        copyin call-site census, and the direct caller trace for the
        x5-derived destination row.
[OUTPUT]: records the 12 `x1=def` copyin rows and their destination classes.
[POS]: host-only destination-provenance follow-up for the kern-rw write-side
       census. It does not close unresolved copyin rows or indirect reachability.
-->

Date: 2026-11-23  
Kernel: iOS 27.0.1 / `24A446`, `lab/kc/kernel-24A446.decompressed`  
Scope: host-only, read-only static analysis. No device action.

## Exact rows

```text
0xfffffff00a20b8ec  0xfffffff00a20b9e0  0xfffffff00a20bb60
0xfffffff00a319c28  0xfffffff00a6ff6a8  0xfffffff00a6ff6c0
0xfffffff00a78f2ac  0xfffffff00a78fe00  0xfffffff00a7909d0
0xfffffff00a7d18c4  0xfffffff00a7d2a9c  0xfffffff00a81eee4
```

## Destination provenance

The rows resolve to authenticated internal pointers, static response buffers,
or internal object state. The only row whose destination was a direct function
argument is `0xfffffff00a78fe00` in function `0xfffffff00a78fd10`.

That function is reached through `0xfffffff00a78f1bc`, which saves `x5` in
`x21` and later performs:

```text
mov x1, x21
bl  0xfffffff00a3acec0       ; copyin
```

The six direct callers of `0xfffffff00a78f1bc` pass `x5` as `0`, `1`, or a
one-bit value derived from an internal flag. They do not pass a kernel buffer
address. At the exact `a78fe00` row, `x1` is therefore a null or low scalar
value, not an attacker-selected kernel destination; the copyin address check
rejects it.

The remaining rows use these bounded classes:

```text
a20b8ec, a20b9e0, a20bb60  authenticated object/ring pointers
a319c28                    kernel object state
a6ff6a8, a6ff6c0           static response buffers
a78f2ac                    authenticated helper-returned object pointer
a7909d0                    authenticated internal table pointer
a7d18c4, a7d2a9c           authenticated object pointers with internal lengths
a81eee4                    zero or internal allocation state
```

## Classification

The 12 exact rows are **clean static negatives for caller-selected kernel
destination selection**. They do not establish an arbitrary `kwrite`.

This result does not close the other 408 `copyin` sites. It also does not close
indirect helper provenance or every possible lifetime state of the internal
objects. No device test was justified, and MiPhone was unavailable.

```text
exact rows reviewed: 12
arbitrary kread: NOT OBSERVED
arbitrary kwrite: NOT OBSERVED
device status: NOT CONTACTED; MiPhone unavailable
```

