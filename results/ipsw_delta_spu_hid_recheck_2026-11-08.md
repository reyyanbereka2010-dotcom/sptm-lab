# IPSW delta and SPU/HID reachability recheck

Date: 2026-11-08  
Device: iPhone14,6 / A15 / t8110  
OS: iOS 27.0.1 / 24A446  
Process: uid 501 `mobile`

## Scope

This pass used the local 24A446 kernelcache and the repository's current
external iOS-27 research checkout. The remaining version-delta candidates were
checked against the live IOService census, with the SPU/HID family exercised
because it was the only newly visible family with app-openable classes.

## Static result

The Workstream-A `mutable_global` rows are not a usable static target. The two
dominant slots, `0xfffffff007bd0980` and `0xfffffff007bd0988`, are zero in the
24A446 image; the image contains no matching `adrp/add + str` writer, and the
callers are runtime-installed dispatch readers. There is no function target to
turn into a write primitive without a kernel debugger or an independent memory
write.

The 24A446→27.3 delta candidates in ANE, AGX, IOHID, DCP, IOGPU, Skywalk, and
USB were filtered against the device's actual service inventory. The known AGX,
ANE, DCP, IOHID, and IOSurface paths are already closed by their service/type
or boundedness checks. `IOUSBHostFamily` and `IOSkywalkFamily` do not appear as
app-openable `(class,type)` pairs on this device.

The external repository remains research-only at its current commit
`5950f89`: its README explicitly reports no kernel R/W, and its A19 GPU path
does not identify an A15 cross-context or kernel-memory primitive.

## Live SPU/HID pass

The helper ran:

```text
fuzzsvc 20 max=96 AppleSPUButtonDriver AppleSPUCT709 AppleSPUHIDDriver AppleSPUMesaDriver IOHIDEventDriver
```

The run completed 19,200 calls. Each class opened only type 2 and exposed the
same three non-`BadArgument` selectors:

| selector | result | observation |
|---:|---:|---|
| 0 | `0xe00002c5` | fixed error path |
| 1 | `0x00000000` | no output or variable structure |
| 2 | `0xe00002cd` | fixed error path |

No selector accepted attacker-controlled variable structure data, no kernel
write/read signal appeared, and the helper stayed alive.

## Identity result

The final device check remained:

```text
uid=501(mobile) euid=501(mobile) gid=501(mobile)
```

`setuid(0)` remained denied. No credential mutation, kernel R/W, panic/reset,
or uid-0 transition was observed.

Verdict: this pass closes the remaining SPU/HID and runtime-dispatch candidates
for the current A15/24A446 target; it does not produce uid 0.
