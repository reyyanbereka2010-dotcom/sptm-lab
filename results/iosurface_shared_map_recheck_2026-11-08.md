# IOSurface shared-map selector recheck — 2026-11-08

Target: iPhone14,6 / A15 / iOS 27.0.1 / build 24A446; helper uid 501.

Ghidra identified table-A selectors 36 and 38 as the two client-shared mapping
handlers. Selector 36 reached its root-tracked region path and returned two
scalar values, but no structure data or kernel-looking pointer:

```text
sel 36, s0=0  -> 0x00000000
SCALAR_OUT[2/2] 0x7043 0x1043f0020
```

Changing the scalar to `1` returned another ordinary pair; `0x100` returned
`0xe00002bd`. Selector 38 returned `0xe00002bf` for scalar inputs 0 and 1.
Selectors 47, 48, and 49 rejected the pinned zero-shaped requests with
`0xe00002c2`. No mapping into an attacker-selected kernel object, kernel
read/write, credential mutation, or uid-0 transition was observed.
