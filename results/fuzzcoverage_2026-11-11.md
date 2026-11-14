# IOKit `fuzzcoverage` receipt

Source receipt: `results/krw_probe_2026-11-11j/fuzzcoverage.log`

The helper opened each named service once (first successful type in 0..3), then attempted every selector in the requested half-open range with every declared shape. `accepted` means the return code was not `kIOReturnBadArgument`; it does not mean success or vulnerability.

## Matrix summary

| Service | Open type | Selectors | Shapes | Calls | Untested |
|---|---:|---:|---:|---:|---|
| `IOSurfaceRoot` | 0 | 36 | 40 | 1440 | none |
| `IOMobileFramebuffer` | 0 | 36 | 40 | 1440 | none |
| `AppleJPEGDriver` | 0 | 36 | 40 | 1440 | none |
| `H1xANELoadBalancer` | 1 | 36 | 40 | 1440 | none |
| `AGXAccelerator` | 1 | 36 | 40 | 1440 | none |
| `AppleCLCD2` | 0 | 36 | 40 | 1440 | none |

Receipt total: `8640` attempted / `8640` expected.

## Per-service totals

| Service | Calls | BadArgument | Accepted/non-BadArgument | Success (0) | Other errors |
|---|---:|---:|---:|---:|---|
| `IOSurfaceRoot` | 1440 | 1427 | 13 | 12 | 0xe00002c1×1 |
| `IOMobileFramebuffer` | 1440 | 1410 | 30 | 12 | 0xe00002bc×3, 0xe00002c1×1, 0xe00002c7×13, 0xe00002e3×1 |
| `AppleJPEGDriver` | 1440 | 1432 | 8 | 2 | 0xe00002bc×3, 0xe00002cc×3 |
| `H1xANELoadBalancer` | 1440 | 1438 | 2 | 2 | none |
| `AGXAccelerator` | 1440 | 1428 | 12 | 1 | 0xe00002be×4, 0xe00002c1×3, 0xe00002c7×4 |
| `AppleCLCD2` | 1440 | 1410 | 30 | 12 | 0xe00002bc×3, 0xe00002c1×1, 0xe00002c7×13, 0xe00002e3×1 |

## Selector coverage

`accepted shapes` is `scalarIn/structIn/scalarOut/structOut`; `output sizes` is the observed `scalarOutCount/structOutCount` for accepted calls only. Error codes are retained even when no output was accepted.

| Service | Sel | Calls | BadArg | Accepted shapes | Return-code histogram | Output sizes |
|---|---:|---:|---:|---|---|---|
| `IOSurfaceRoot` | 0 | 40 | 40 | — | 0xe00002c2×40 | — |
| `IOSurfaceRoot` | 1 | 40 | 40 | — | 0xe00002c2×40 | — |
| `IOSurfaceRoot` | 2 | 40 | 40 | — | 0xe00002c2×40 | — |
| `IOSurfaceRoot` | 3 | 40 | 40 | — | 0xe00002c2×40 | — |
| `IOSurfaceRoot` | 4 | 40 | 40 | — | 0xe00002c2×40 | — |
| `IOSurfaceRoot` | 5 | 40 | 40 | — | 0xe00002c2×40 | — |
| `IOSurfaceRoot` | 6 | 40 | 40 | — | 0xe00002c2×40 | — |
| `IOSurfaceRoot` | 7 | 40 | 40 | — | 0xe00002c2×40 | — |
| `IOSurfaceRoot` | 8 | 40 | 40 | — | 0xe00002c2×40 | — |
| `IOSurfaceRoot` | 9 | 40 | 40 | — | 0xe00002c2×40 | — |
| `IOSurfaceRoot` | 10 | 40 | 40 | — | 0xe00002c2×40 | — |
| `IOSurfaceRoot` | 11 | 40 | 40 | — | 0xe00002c2×40 | — |
| `IOSurfaceRoot` | 12 | 40 | 40 | — | 0xe00002c2×40 | — |
| `IOSurfaceRoot` | 13 | 40 | 40 | — | 0xe00002c2×40 | — |
| `IOSurfaceRoot` | 14 | 40 | 40 | — | 0xe00002c2×40 | — |
| `IOSurfaceRoot` | 15 | 40 | 40 | — | 0xe00002c2×40 | — |
| `IOSurfaceRoot` | 16 | 40 | 40 | — | 0xe00002c2×40 | — |
| `IOSurfaceRoot` | 17 | 40 | 40 | — | 0xe00002c2×40 | — |
| `IOSurfaceRoot` | 18 | 40 | 40 | — | 0xe00002c2×40 | — |
| `IOSurfaceRoot` | 19 | 40 | 29 | 0/4/0/0, 0/8/0/0, 0/12/0/0, 0/16/0/0, 0/24/0/0, 0/32/0/0, 0/48/0/0, 0/64/0/0, 0/128/0/0, 0/88/0/0, 0/256/0/0 | 0x00000000×11, 0xe00002c2×29 | 0/0×11 |
| `IOSurfaceRoot` | 20 | 40 | 40 | — | 0xe00002c2×40 | — |
| `IOSurfaceRoot` | 21 | 40 | 40 | — | 0xe00002c2×40 | — |
| `IOSurfaceRoot` | 22 | 40 | 40 | — | 0xe00002c2×40 | — |
| `IOSurfaceRoot` | 23 | 40 | 40 | — | 0xe00002c2×40 | — |
| `IOSurfaceRoot` | 24 | 40 | 40 | — | 0xe00002c2×40 | — |
| `IOSurfaceRoot` | 25 | 40 | 40 | — | 0xe00002c2×40 | — |
| `IOSurfaceRoot` | 26 | 40 | 40 | — | 0xe00002c2×40 | — |
| `IOSurfaceRoot` | 27 | 40 | 40 | — | 0xe00002c2×40 | — |
| `IOSurfaceRoot` | 28 | 40 | 40 | — | 0xe00002c2×40 | — |
| `IOSurfaceRoot` | 29 | 40 | 40 | — | 0xe00002c2×40 | — |
| `IOSurfaceRoot` | 30 | 40 | 39 | 1/0/0/0 | 0xe00002c1×1, 0xe00002c2×39 | 0/0×1 |
| `IOSurfaceRoot` | 31 | 40 | 40 | — | 0xe00002c2×40 | — |
| `IOSurfaceRoot` | 32 | 40 | 39 | 0/0/1/0 | 0x00000000×1, 0xe00002c2×39 | 1/0×1 |
| `IOSurfaceRoot` | 33 | 40 | 40 | — | 0xe00002c2×40 | — |
| `IOSurfaceRoot` | 34 | 40 | 40 | — | 0xe00002c2×40 | — |
| `IOSurfaceRoot` | 35 | 40 | 40 | — | 0xe00002c2×40 | — |
| `IOMobileFramebuffer` | 0 | 40 | 39 | 3/0/0/0 | 0xe00002c2×39, 0xe00002c7×1 | 0/0×1 |
| `IOMobileFramebuffer` | 1 | 40 | 39 | 0/0/0/0 | 0xe00002c2×39, 0xe00002c7×1 | 0/0×1 |
| `IOMobileFramebuffer` | 2 | 40 | 39 | 0/0/0/0 | 0xe00002c2×39, 0xe00002c7×1 | 0/0×1 |
| `IOMobileFramebuffer` | 3 | 40 | 39 | 2/0/1/0 | 0xe00002bc×1, 0xe00002c2×39 | 1/0×1 |
| `IOMobileFramebuffer` | 4 | 40 | 39 | 0/0/1/0 | 0x00000000×1, 0xe00002c2×39 | 1/0×1 |
| `IOMobileFramebuffer` | 5 | 40 | 40 | — | 0xe00002c2×40 | — |
| `IOMobileFramebuffer` | 6 | 40 | 39 | 3/0/0/0 | 0xe00002c2×39, 0xe00002e3×1 | 0/0×1 |
| `IOMobileFramebuffer` | 7 | 40 | 39 | 0/0/1/0 | 0x00000000×1, 0xe00002c2×39 | 1/0×1 |
| `IOMobileFramebuffer` | 8 | 40 | 40 | — | 0xe00002c2×40 | — |
| `IOMobileFramebuffer` | 9 | 40 | 39 | 2/0/0/0 | 0xe00002c2×39, 0xe00002c7×1 | 0/0×1 |
| `IOMobileFramebuffer` | 10 | 40 | 39 | 1/0/0/0 | 0xe00002c2×39, 0xe00002c7×1 | 0/0×1 |
| `IOMobileFramebuffer` | 11 | 40 | 39 | 2/0/0/0 | 0xe00002c2×39, 0xe00002c7×1 | 0/0×1 |
| `IOMobileFramebuffer` | 12 | 40 | 39 | 1/0/0/0 | 0x00000000×1, 0xe00002c2×39 | 0/0×1 |
| `IOMobileFramebuffer` | 13 | 40 | 39 | 1/0/0/0 | 0x00000000×1, 0xe00002c2×39 | 0/0×1 |
| `IOMobileFramebuffer` | 14 | 40 | 39 | 2/0/1/0 | 0x00000000×1, 0xe00002c2×39 | 1/0×1 |
| `IOMobileFramebuffer` | 15 | 40 | 39 | 2/0/1/0 | 0xe00002bc×1, 0xe00002c2×39 | 1/0×1 |
| `IOMobileFramebuffer` | 16 | 40 | 39 | 1/0/0/0 | 0xe00002c2×39, 0xe00002c7×1 | 0/0×1 |
| `IOMobileFramebuffer` | 17 | 40 | 40 | — | 0xe00002c2×40 | — |
| `IOMobileFramebuffer` | 18 | 40 | 39 | 0/0/1/0 | 0x00000000×1, 0xe00002c2×39 | 1/0×1 |
| `IOMobileFramebuffer` | 19 | 40 | 39 | 1/0/0/0 | 0x00000000×1, 0xe00002c2×39 | 0/0×1 |
| `IOMobileFramebuffer` | 20 | 40 | 39 | 2/0/0/0 | 0xe00002bc×1, 0xe00002c2×39 | 0/0×1 |
| `IOMobileFramebuffer` | 21 | 40 | 39 | 2/0/0/0 | 0xe00002c2×39, 0xe00002c7×1 | 0/0×1 |
| `IOMobileFramebuffer` | 22 | 40 | 39 | 1/0/0/0 | 0xe00002c2×39, 0xe00002c7×1 | 0/0×1 |
| `IOMobileFramebuffer` | 23 | 40 | 39 | 2/0/0/0 | 0xe00002c1×1, 0xe00002c2×39 | 0/0×1 |
| `IOMobileFramebuffer` | 24 | 40 | 40 | — | 0xe00002c2×40 | — |
| `IOMobileFramebuffer` | 25 | 40 | 39 | 0/0/1/0 | 0x00000000×1, 0xe00002c2×39 | 1/0×1 |
| `IOMobileFramebuffer` | 26 | 40 | 39 | 0/0/0/0 | 0x00000000×1, 0xe00002c2×39 | 0/0×1 |
| `IOMobileFramebuffer` | 27 | 40 | 40 | — | 0xe00002c2×40 | — |
| `IOMobileFramebuffer` | 28 | 40 | 39 | 0/0/1/0 | 0x00000000×1, 0xe00002c2×39 | 1/0×1 |
| `IOMobileFramebuffer` | 29 | 40 | 40 | — | 0xe00002c2×40 | — |
| `IOMobileFramebuffer` | 30 | 40 | 39 | 1/0/0/0 | 0xe00002c2×39, 0xe00002c7×1 | 0/0×1 |
| `IOMobileFramebuffer` | 31 | 40 | 39 | 1/0/0/0 | 0x00000000×1, 0xe00002c2×39 | 0/0×1 |
| `IOMobileFramebuffer` | 32 | 40 | 39 | 2/0/0/0 | 0xe00002c2×39, 0xe00002c7×1 | 0/0×1 |
| `IOMobileFramebuffer` | 33 | 40 | 39 | 1/0/0/0 | 0x00000000×1, 0xe00002c2×39 | 0/0×1 |
| `IOMobileFramebuffer` | 34 | 40 | 39 | 1/0/0/0 | 0xe00002c2×39, 0xe00002c7×1 | 0/0×1 |
| `IOMobileFramebuffer` | 35 | 40 | 39 | 1/0/0/0 | 0xe00002c2×39, 0xe00002c7×1 | 0/0×1 |
| `AppleJPEGDriver` | 0 | 40 | 39 | 0/0/0/0 | 0x00000000×1, 0xe00002c2×39 | 0/0×1 |
| `AppleJPEGDriver` | 1 | 40 | 39 | 0/88/0/88 | 0xe00002c2×39, 0xe00002cc×1 | 0/88×1 |
| `AppleJPEGDriver` | 2 | 40 | 39 | 0/0/0/0 | 0x00000000×1, 0xe00002c2×39 | 0/0×1 |
| `AppleJPEGDriver` | 3 | 40 | 39 | 0/88/0/88 | 0xe00002c2×39, 0xe00002cc×1 | 0/88×1 |
| `AppleJPEGDriver` | 4 | 40 | 39 | 0/4096/0/4096 | 0xe00002bc×1, 0xe00002c2×39 | 0/4096×1 |
| `AppleJPEGDriver` | 5 | 40 | 39 | 0/4096/0/4096 | 0xe00002c2×39, 0xe00002cc×1 | 0/4096×1 |
| `AppleJPEGDriver` | 6 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AppleJPEGDriver` | 7 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AppleJPEGDriver` | 8 | 40 | 39 | 0/4/0/0 | 0xe00002bc×1, 0xe00002c2×39 | 0/0×1 |
| `AppleJPEGDriver` | 9 | 40 | 39 | 0/0/0/0 | 0xe00002bc×1, 0xe00002c2×39 | 0/0×1 |
| `AppleJPEGDriver` | 10 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AppleJPEGDriver` | 11 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AppleJPEGDriver` | 12 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AppleJPEGDriver` | 13 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AppleJPEGDriver` | 14 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AppleJPEGDriver` | 15 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AppleJPEGDriver` | 16 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AppleJPEGDriver` | 17 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AppleJPEGDriver` | 18 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AppleJPEGDriver` | 19 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AppleJPEGDriver` | 20 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AppleJPEGDriver` | 21 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AppleJPEGDriver` | 22 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AppleJPEGDriver` | 23 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AppleJPEGDriver` | 24 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AppleJPEGDriver` | 25 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AppleJPEGDriver` | 26 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AppleJPEGDriver` | 27 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AppleJPEGDriver` | 28 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AppleJPEGDriver` | 29 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AppleJPEGDriver` | 30 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AppleJPEGDriver` | 31 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AppleJPEGDriver` | 32 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AppleJPEGDriver` | 33 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AppleJPEGDriver` | 34 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AppleJPEGDriver` | 35 | 40 | 40 | — | 0xe00002c2×40 | — |
| `H1xANELoadBalancer` | 0 | 40 | 40 | — | 0xe00002c2×40 | — |
| `H1xANELoadBalancer` | 1 | 40 | 39 | 0/0/0/0 | 0x00000000×1, 0xe00002c2×39 | 0/0×1 |
| `H1xANELoadBalancer` | 2 | 40 | 40 | — | 0xe00002c2×40 | — |
| `H1xANELoadBalancer` | 3 | 40 | 40 | — | 0xe00002c2×40 | — |
| `H1xANELoadBalancer` | 4 | 40 | 40 | — | 0xe00002c2×40 | — |
| `H1xANELoadBalancer` | 5 | 40 | 40 | — | 0xe00002c2×40 | — |
| `H1xANELoadBalancer` | 6 | 40 | 40 | — | 0xe00002c2×40 | — |
| `H1xANELoadBalancer` | 7 | 40 | 40 | — | 0xe00002c2×40 | — |
| `H1xANELoadBalancer` | 8 | 40 | 40 | — | 0xe00002c2×40 | — |
| `H1xANELoadBalancer` | 9 | 40 | 40 | — | 0xe00002c2×40 | — |
| `H1xANELoadBalancer` | 10 | 40 | 39 | 1/0/0/0 | 0x00000000×1, 0xe00002c2×39 | 0/0×1 |
| `H1xANELoadBalancer` | 11 | 40 | 40 | — | 0xe00002c2×40 | — |
| `H1xANELoadBalancer` | 12 | 40 | 40 | — | 0xe00002c2×40 | — |
| `H1xANELoadBalancer` | 13 | 40 | 40 | — | 0xe00002c2×40 | — |
| `H1xANELoadBalancer` | 14 | 40 | 40 | — | 0xe00002c2×40 | — |
| `H1xANELoadBalancer` | 15 | 40 | 40 | — | 0xe00002c2×40 | — |
| `H1xANELoadBalancer` | 16 | 40 | 40 | — | 0xe00002c2×40 | — |
| `H1xANELoadBalancer` | 17 | 40 | 40 | — | 0xe00002c2×40 | — |
| `H1xANELoadBalancer` | 18 | 40 | 40 | — | 0xe00002c2×40 | — |
| `H1xANELoadBalancer` | 19 | 40 | 40 | — | 0xe00002c2×40 | — |
| `H1xANELoadBalancer` | 20 | 40 | 40 | — | 0xe00002c2×40 | — |
| `H1xANELoadBalancer` | 21 | 40 | 40 | — | 0xe00002c2×40 | — |
| `H1xANELoadBalancer` | 22 | 40 | 40 | — | 0xe00002c2×40 | — |
| `H1xANELoadBalancer` | 23 | 40 | 40 | — | 0xe00002c2×40 | — |
| `H1xANELoadBalancer` | 24 | 40 | 40 | — | 0xe00002c2×40 | — |
| `H1xANELoadBalancer` | 25 | 40 | 40 | — | 0xe00002c2×40 | — |
| `H1xANELoadBalancer` | 26 | 40 | 40 | — | 0xe00002c2×40 | — |
| `H1xANELoadBalancer` | 27 | 40 | 40 | — | 0xe00002c2×40 | — |
| `H1xANELoadBalancer` | 28 | 40 | 40 | — | 0xe00002c2×40 | — |
| `H1xANELoadBalancer` | 29 | 40 | 40 | — | 0xe00002c2×40 | — |
| `H1xANELoadBalancer` | 30 | 40 | 40 | — | 0xe00002c2×40 | — |
| `H1xANELoadBalancer` | 31 | 40 | 40 | — | 0xe00002c2×40 | — |
| `H1xANELoadBalancer` | 32 | 40 | 40 | — | 0xe00002c2×40 | — |
| `H1xANELoadBalancer` | 33 | 40 | 40 | — | 0xe00002c2×40 | — |
| `H1xANELoadBalancer` | 34 | 40 | 40 | — | 0xe00002c2×40 | — |
| `H1xANELoadBalancer` | 35 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AGXAccelerator` | 0 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AGXAccelerator` | 1 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AGXAccelerator` | 2 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AGXAccelerator` | 3 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AGXAccelerator` | 4 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AGXAccelerator` | 5 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AGXAccelerator` | 6 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AGXAccelerator` | 7 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AGXAccelerator` | 8 | 40 | 36 | 0/256/0/256, 0/88/0/88, 0/1024/0/1024, 0/4096/0/4096 | 0xe00002be×4, 0xe00002c2×36 | 0/1024×1, 0/256×1, 0/4096×1, 0/88×1 |
| `AGXAccelerator` | 9 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AGXAccelerator` | 10 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AGXAccelerator` | 11 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AGXAccelerator` | 12 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AGXAccelerator` | 13 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AGXAccelerator` | 14 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AGXAccelerator` | 15 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AGXAccelerator` | 16 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AGXAccelerator` | 17 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AGXAccelerator` | 18 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AGXAccelerator` | 19 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AGXAccelerator` | 20 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AGXAccelerator` | 21 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AGXAccelerator` | 22 | 40 | 36 | 0/0/0/0, 0/0/0/88, 0/0/0/256, 0/0/0/1032 | 0xe00002c2×36, 0xe00002c7×4 | 0/0×1, 0/1032×1, 0/256×1, 0/88×1 |
| `AGXAccelerator` | 23 | 40 | 39 | 0/0/1/0 | 0x00000000×1, 0xe00002c2×39 | 1/0×1 |
| `AGXAccelerator` | 24 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AGXAccelerator` | 25 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AGXAccelerator` | 26 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AGXAccelerator` | 27 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AGXAccelerator` | 28 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AGXAccelerator` | 29 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AGXAccelerator` | 30 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AGXAccelerator` | 31 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AGXAccelerator` | 32 | 40 | 39 | 2/0/0/0 | 0xe00002c1×1, 0xe00002c2×39 | 0/0×1 |
| `AGXAccelerator` | 33 | 40 | 39 | 2/0/0/0 | 0xe00002c1×1, 0xe00002c2×39 | 0/0×1 |
| `AGXAccelerator` | 34 | 40 | 39 | 1/0/1/0 | 0xe00002c1×1, 0xe00002c2×39 | 1/0×1 |
| `AGXAccelerator` | 35 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AppleCLCD2` | 0 | 40 | 39 | 3/0/0/0 | 0xe00002c2×39, 0xe00002c7×1 | 0/0×1 |
| `AppleCLCD2` | 1 | 40 | 39 | 0/0/0/0 | 0xe00002c2×39, 0xe00002c7×1 | 0/0×1 |
| `AppleCLCD2` | 2 | 40 | 39 | 0/0/0/0 | 0xe00002c2×39, 0xe00002c7×1 | 0/0×1 |
| `AppleCLCD2` | 3 | 40 | 39 | 2/0/1/0 | 0xe00002bc×1, 0xe00002c2×39 | 1/0×1 |
| `AppleCLCD2` | 4 | 40 | 39 | 0/0/1/0 | 0x00000000×1, 0xe00002c2×39 | 1/0×1 |
| `AppleCLCD2` | 5 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AppleCLCD2` | 6 | 40 | 39 | 3/0/0/0 | 0xe00002c2×39, 0xe00002e3×1 | 0/0×1 |
| `AppleCLCD2` | 7 | 40 | 39 | 0/0/1/0 | 0x00000000×1, 0xe00002c2×39 | 1/0×1 |
| `AppleCLCD2` | 8 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AppleCLCD2` | 9 | 40 | 39 | 2/0/0/0 | 0xe00002c2×39, 0xe00002c7×1 | 0/0×1 |
| `AppleCLCD2` | 10 | 40 | 39 | 1/0/0/0 | 0xe00002c2×39, 0xe00002c7×1 | 0/0×1 |
| `AppleCLCD2` | 11 | 40 | 39 | 2/0/0/0 | 0xe00002c2×39, 0xe00002c7×1 | 0/0×1 |
| `AppleCLCD2` | 12 | 40 | 39 | 1/0/0/0 | 0x00000000×1, 0xe00002c2×39 | 0/0×1 |
| `AppleCLCD2` | 13 | 40 | 39 | 1/0/0/0 | 0x00000000×1, 0xe00002c2×39 | 0/0×1 |
| `AppleCLCD2` | 14 | 40 | 39 | 2/0/1/0 | 0x00000000×1, 0xe00002c2×39 | 1/0×1 |
| `AppleCLCD2` | 15 | 40 | 39 | 2/0/1/0 | 0xe00002bc×1, 0xe00002c2×39 | 1/0×1 |
| `AppleCLCD2` | 16 | 40 | 39 | 1/0/0/0 | 0xe00002c2×39, 0xe00002c7×1 | 0/0×1 |
| `AppleCLCD2` | 17 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AppleCLCD2` | 18 | 40 | 39 | 0/0/1/0 | 0x00000000×1, 0xe00002c2×39 | 1/0×1 |
| `AppleCLCD2` | 19 | 40 | 39 | 1/0/0/0 | 0x00000000×1, 0xe00002c2×39 | 0/0×1 |
| `AppleCLCD2` | 20 | 40 | 39 | 2/0/0/0 | 0xe00002bc×1, 0xe00002c2×39 | 0/0×1 |
| `AppleCLCD2` | 21 | 40 | 39 | 2/0/0/0 | 0xe00002c2×39, 0xe00002c7×1 | 0/0×1 |
| `AppleCLCD2` | 22 | 40 | 39 | 1/0/0/0 | 0xe00002c2×39, 0xe00002c7×1 | 0/0×1 |
| `AppleCLCD2` | 23 | 40 | 39 | 2/0/0/0 | 0xe00002c1×1, 0xe00002c2×39 | 0/0×1 |
| `AppleCLCD2` | 24 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AppleCLCD2` | 25 | 40 | 39 | 0/0/1/0 | 0x00000000×1, 0xe00002c2×39 | 1/0×1 |
| `AppleCLCD2` | 26 | 40 | 39 | 0/0/0/0 | 0x00000000×1, 0xe00002c2×39 | 0/0×1 |
| `AppleCLCD2` | 27 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AppleCLCD2` | 28 | 40 | 39 | 0/0/1/0 | 0x00000000×1, 0xe00002c2×39 | 1/0×1 |
| `AppleCLCD2` | 29 | 40 | 40 | — | 0xe00002c2×40 | — |
| `AppleCLCD2` | 30 | 40 | 39 | 1/0/0/0 | 0xe00002c2×39, 0xe00002c7×1 | 0/0×1 |
| `AppleCLCD2` | 31 | 40 | 39 | 1/0/0/0 | 0x00000000×1, 0xe00002c2×39 | 0/0×1 |
| `AppleCLCD2` | 32 | 40 | 39 | 2/0/0/0 | 0xe00002c2×39, 0xe00002c7×1 | 0/0×1 |
| `AppleCLCD2` | 33 | 40 | 39 | 1/0/0/0 | 0x00000000×1, 0xe00002c2×39 | 0/0×1 |
| `AppleCLCD2` | 34 | 40 | 39 | 1/0/0/0 | 0xe00002c2×39, 0xe00002c7×1 | 0/0×1 |
| `AppleCLCD2` | 35 | 40 | 39 | 1/0/0/0 | 0xe00002c2×39, 0xe00002c7×1 | 0/0×1 |

## Matrix gaps / untested cases

The receipt proves completeness only for its declared matrix. It does **not** cover:

- selectors >=36;
- service open types >3, or alternate successful types when the first type opens;
- services absent from the six-name list;
- nonzero, structured, malformed, asynchronous, mapped-memory, or stateful inputs;
- output sizes larger than the declared shape set (structIn/structOut max 4096);
- encoded/PAC pointers, unaligned pointers, or pointers present only in a partial less-than-8-byte tail;
- output written on a failing call before the return code is delivered (the scanner now scans raw output buffers regardless of return code, but no such output was observed in this receipt).

The post-predicate validation receipt `results/krw_probe_2026-11-11j/fuzzscan.log` ran the same 8,640-call matrix and reported `output-pointer candidates=0`. The scanner is a candidate detector only and performs no dereference or write.
