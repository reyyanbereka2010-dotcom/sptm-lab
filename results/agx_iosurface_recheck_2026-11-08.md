# AGX / IOSurface consumer recheck — iPhone14,6 / 24A446 — 2026-11-08

This pass used the installed helper over the USB tunnel. The target remained
`uid=501(mobile) euid=501(mobile) gid=501(mobile)` before and after each run.

## Exact-shape dispatch

`selsweep svc=AGXAcceleratorG14P pats=4 secs=30` opened the type-1 client and
made 92 calls across the 23 declared selectors. It reported `0 reached` under
the generated exact-shape table. The generic-shape pass was more informative:

```
fuzzsvc: AGXAcceleratorG14P type 1, 880 calls
sel 8: si=0, st=88/256/1024/4096, so=0, same return 0xe00002be
```

The non-BadArgument result is handler coverage, not a write or leak.

## Crafted resource path

`f1test agx` created a normal IOSurface and the accepted compressed-plane
32-bit-wrap surface, then invoked AGX selector 8 with resource type `0x82`:

```
normal: kr=0, span=0x4000
wrap:   kr=0, span=0x10000
```

`f1test geom agx` repeated the path with large logical geometries backed by
small allocations. The 2048×524288, 2048×262144, and 2048×1048576 cases were
accepted by IOSurface, but AGX returned `span=0x10000` for each, equal to the
allocation. The 2048×96 and normal-plane controls returned their allocation
lengths as well. No cross-object GPU window was observed.

The IOSurface compressed-plane validator still accepts the 32-bit wrap, but
this consumer sizes the exported resource from the backing allocation. That
is a validation defect without a measured kernel-memory write primitive.

## Scaler controls

The same crafted surface was passed through `IOSurfaceAccelerator`:

```
ctrl: transfer kr=0; destination 0x41 hits=24576/24576
src:  transfer kr=0; destination in-range hits=16384/16384;
      bytes after 0x4000 nonzero=0/49152
dst:  transfer kr=0; own destination 0x42 hits=8192/16384;
      0/16 neighbouring victim buffers contained 0x42
```

The source path did not read beyond the 0x4000 destination, and the
destination path did not corrupt any neighbouring victim. The partial own
destination fill is not evidence of a cross-object write.

## Root check

`tryroot` still returned `EPERM` for `setuid(0)`, `seteuid(0)`, and
`setreuid(0,0)`; task ports and host privileged ports remained unavailable.

**Verdict:** AGX selector 8 and the IOSurface wrap are live, but this recheck
did not produce a kernel read, kernel write, credential mutation, or UID 0.
