# G5 copyin memory-destination recheck — no caller-selected kernel destination (2026-11-23)

<!--
[INPUT]: depends on the pinned 24A446 decompressed kernelcache, the G5
        copyin call-site census, and the direct caller trace for the only
        eight-argument destination candidate.
[OUTPUT]: records the 13 `x1=mem` copyin rows and their destination provenance.
[POS]: host-only source/destination follow-up for the kern-rw write-side
       census. It does not close unresolved allocator or indirect-call data.
-->

Date: 2026-11-23  
Kernel: iOS 27.0.1 / `24A446`, `lab/kc/kernel-24A446.decompressed`  
Scope: host-only, read-only static analysis. No device action.

## Question

Do the 13 G5 `copyin` rows whose destination is loaded from memory accept a
caller-selected kernel destination and therefore expose an arbitrary `kwrite`?

## Exact rows

```text
0xfffffff00a20cb38  0xfffffff00a35c480  0xfffffff00a37dd7c
0xfffffff00a3b4a94  0xfffffff00a481e20  0xfffffff00a7168bc
0xfffffff00a716a90  0xfffffff00a7377ac  0xfffffff00a75b364
0xfffffff00a760114  0xfffffff00a7c76a4  0xfffffff00a7d01ec
0xfffffff00a7d1cb0
```

## Destination provenance

The rows resolve to the following destination classes:

| Destination class | Exact rows | Evidence |
|---|---:|---|
| Stack or stack-derived output | 5 | `a20cb38`, `a35c480`, `a3b4a94`, `a7168bc`, and `a7377ac` use stack-held output state. For `a35c480`, the sole direct caller passes `x7 = sp+0x88`; the callee copies `x7` to `x27` and uses it as `x1`. |
| Kernel-global or initialized allocation | 2 | `a37dd7c` uses the one-time global buffer allocated by `a2b289c`; `a760114` uses the initialized buffer at `[x24+0x770]`. |
| Object-owned or helper-returned buffer | 3 | `a481e20`, `a716a90`, and `a7d1cb0` use pointers held in validated kernel objects or helper state, not raw user addresses. |
| Span-checked internal ring/buffer | 3 | `a75b364`, `a7c76a4`, and `a7d01ec` use internal response/ring buffers with fixed or explicit span checks before copying. |

The direct caller trace for `0xfffffff00a35bd04` found one caller at
`0xfffffff00a3582fc`. Immediately before the call it sets
`x7 = sp + 0x88` and passes that stack address as the callee's eighth
argument. The callee's `x27 = x7` therefore cannot be an app-selected kernel
address at the exact `0xfffffff00a35c480` row.

## Classification

The 13 exact rows are **clean static negatives for caller-selected kernel
destination selection**. They do not establish an arbitrary `kwrite`.

This result does not close the other 407 `copyin` sites. It also does not
close indirect helper provenance or prove that internal buffers are safe under
every lifetime state. No device test was justified, and MiPhone was
unavailable.

```text
exact rows reviewed: 13
arbitrary kread: NOT OBSERVED
arbitrary kwrite: NOT OBSERVED
device status: NOT CONTACTED; MiPhone unavailable
```

