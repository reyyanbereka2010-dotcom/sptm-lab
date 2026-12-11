# G5 copyin allocator-return destination recheck — internal allocation (2026-11-23)

<!--
[INPUT]: depends on the pinned 24A446 decompressed kernelcache, the G5
        copyin call-site census, and the disassembly of the allocator-return
        site at 0xfffffff00a730fc4.
[OUTPUT]: records the one `x1=callret` copyin row and resolves its indirect
         entry through the 24A446 BSD syscall table.
[POS]: host-only source/destination follow-up for the kern-rw write-side
       census. It closes the exact caller-selected-destination and
       app-facing-entry questions for this row only.
-->

Date: 2026-11-23; reachability follow-up: 2026-11-24  
Kernel: iOS 27.0.1 / `24A446`, `lab/kc/kernel-24A446.decompressed`  
Scope: host-only, read-only static analysis. No device action.

## Exact row

```text
copyin site:  0xfffffff00a730fc4
function:     0xfffffff00a72fd08
destination:  x1 = return value of 0xfffffff00a2b6a18
length:       x2 = [sp + 0x290]
```

Immediately before the site, the function enforces:

```text
ldr  x8, [sp, #0x290]
sub  x8, x8, #1
cmp  x8, #0x3ff
b.hi reject
...
ldp  x0, x1, [0xfffffff007c6ee48]
mov  w2, #0x8004
bl   0xfffffff00a2b6a18
mov  x1, x0
ldr  x2, [sp, #0x290]
ldr  x0, [sp, #0x298]
bl   0xfffffff00a3acec0
```

The return value used as the kernel destination comes from the internal
zone/allocator routine `0xfffffff00a2b6a18`. That routine removes or obtains
an allocator-owned object from kernel-maintained zone state; it does not take
a caller-supplied kernel address as its return value. The copy length is
bounded to at most `0x400` by the preceding check.

## Reachability boundary

The enclosing function has zero direct branch callers in the pinned image and
one constant-table pointer reference at `0xfffffff007c269b0`. The follow-up
decodes that reference as a BSD syscall entry:

```text
0xfffffff007c269b0 - 0xfffffff007c252d0 = 0x16e0
0x16e0 / 24 = 244
slot 244 = SYS_posix_spawn
```

The fixup-decoded syscall-table entry points directly to
`0xfffffff00a72fd08`. The function is therefore app-facing through the
`posix_spawn` syscall in the pinned image. This resolves the prior indirect
reachability residual for the exact function. It does not change the exact
destination provenance: the `copyin` destination is an allocator return, not
a caller-selected address.

## Classification

This is a **clean static negative for caller-selected kernel-destination
selection and app-facing entry resolution at the exact row**. It does not
establish an arbitrary `kwrite`.

```text
exact rows reviewed: 1
arbitrary kread: NOT OBSERVED
arbitrary kwrite: NOT OBSERVED
indirect reachability: RESOLVED — BSD slot 244 / posix_spawn
device status: NOT CONTACTED; MiPhone unavailable
```

