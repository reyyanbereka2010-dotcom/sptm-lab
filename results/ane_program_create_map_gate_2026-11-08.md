# ANE program-create mapping gate — 2026-11-08

Target: iPhone14,6 / A15 / iOS 27.0.1 / build 24A446; helper uid 501.

## Ghidra result

The 24A446 `ANE_DoProgramCreate` path at `0xfffffff008a039e4` accepts only
the outer sizes `0xd88` and `0xe8` before tail-calling
`0xfffffff0089fca98`. Ghidra decompilation of that helper shows it creates
two `IOMemoryDescriptor` objects with `withAddressRange(address, size,
options, task)`-like arguments, obtains each mapping's virtual address, and
returns `0xe00002bd`/`0xe00002c2` before calling the program parser when either
mapping address is zero. The PIBMI indexed access is therefore downstream of
this mapping gate.

## Live variants

The helper was rebuilt and deployed with two controlled knobs: `mem=iosurface`
or `mem=anon`, and `inner=zero` or `inner=va`. The four combinations all
returned the same result after selector 0 succeeded:

```text
sel0 (DoProgramConnectANE): kr=0x00000000
sel2 (DoProgramCreate): kr=0xe00002c2
```

`inner=va` used the actual mapped user address of the descriptor buffer; the
anonymous variant used two writable, mlocked `mmap(MAP_ANON|MAP_PRIVATE)` pages.
Neither changed the result. This falsifies both the zero-inner-pointer and
IOSurface-backing explanations for the gate failure.

## Verdict

The ANE parser/write candidate remains statically interesting but is not
reachable through a valid program object on this device. No kernel read/write,
credential mutation, or uid-0 transition was observed; the authoritative
identity remained `uid=501 euid=501 gid=501`.
