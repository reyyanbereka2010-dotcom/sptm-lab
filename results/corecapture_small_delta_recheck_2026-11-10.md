# CoreCapture small-delta recheck — 24A446 → 24B119

## Verdict

The semantic delta is most consistent with protocol/state hardening or
normalization, not a new kernel read/write primitive. Confidence: **medium**.

## Exact diff

`com.apple.driver.corecapture` has 880 functions in both builds. The semantic
pass reports three changed functions:

* `0xfffffff00a137068 → 0xfffffff00a173f58`: one immediate changes from
  `add x10, x8, #0xb3e` to `#0x9ce`.
* `0xfffffff00a140f48 → 0xfffffff00a17de38`: the same one-immediate change.
* `0xfffffff00a14f7f8 → 0xfffffff00a18c6e8`: 39 additional instructions.

The first two changes are address formation from an `adrp` page into the
corecapture string pool; they are relocation/layout changes, not changed
validation or memory access logic.

The third function is referenced by `vtable for CCIOService`, slot 12
(`0x60`) in both builds. B119 inserts the following 13 times before handling
different internal message tags:

```asm
ldr x11, [x22, #8]
and x11, x11, #0xfffffffffffffeff
str x11, [x22, #8]
```

The mask clears bit 8 in the record at `x22 + 8`. At entry, `x22` is loaded
from `[x1 + 0x18]`; the same record's tag at `[x22]` and fields at `+0x10`
and `+0x20` drive the dispatch and validation. The stores are fixed,
object-relative writes. No user pointer, `copyin`, `copyout`, arbitrary
destination calculation, or attacker-controlled value-to-address path was
identified.

## Reachability on MiPhone

The device-side check was deliberately bounded to registry enumeration and
open/close:

```text
device: MiPhone / iPhone14,6 / A15 / iOS 27.0.1 / 24A446
svcscan: 1722 nodes, 388 classes, 20 openable classes
CCIOService: type 0..7 -> 0xe00002e2 for every type
CCDataPipe: type 0..7 -> 0xe00002c7 (Unsupported)
CCLogPipe: type 0..7 -> 0xe00002c7 (Unsupported)
```

The live scan did not classify any corecapture class as openable. Therefore a
sandboxed app could not reach this function through the tested IOServiceOpen
surface. An older saved scan listed corecapture classes in an openable list,
but it has no device identity and was not reproduced; it is not treated as
current reachability evidence.

## Security conclusion

This is a real B119 code change, but the evidence supports an internal
state-bit clear in a privileged corecapture protocol. It does not establish
an OOB, UAF, arbitrary kernel write, kernel read, pointer disclosure, or
kernel R/W. No further MiPhone pressure or selector sweep is justified for
this candidate.
