# AppleUSBDeviceNCM pairing-artifact recheck — A15 / 24A446 → 24B119

## Scope

This is a static correction to the small added-UB inventory. It checks the
short `com.apple.driver.AppleUSBDeviceNCM` row that initially paired the A446
teardown body with the wrong B119 function. No USB traffic, malformed device
input, crash pressure, kernel-memory access, or credential change was used.

## Exact pairing

The inventory initially reported:

```text
A446  0xfffffff00948c994  (82 instructions)
B119  0xfffffff0094c6ce0  (52 instructions)
```

That pairing is a function-boundary artifact. The B119 address is the next
initializer: it allocates the driver's internal object, creates two fixed
configuration records, and loops over those records. It is not the semantic
counterpart of the A446 teardown function.

The exact function-boundary pairing is:

```text
A446  0xfffffff00948c994 .. 0xfffffff00948cadc  (82 instructions)
B119  0xfffffff0094c6b98 .. 0xfffffff0094c6ce0  (82 instructions)
```

Both bodies:

- take the driver object in `x0` and test the same state byte at `object+0x188`;
- run the same three internal cleanup helpers on the teardown path;
- authenticate and call the same object-owned callbacks through `object+0x1e8`;
- conditionally release the two object-owned resources at `+0x208` and `+0x210`;
- write only through the driver's authenticated vtable/object state.

The changed addresses and helper targets reflect the A446→B119 layout shift.
The stores and indirect calls remain object-owned; there is no user pointer,
user-controlled index, copyout, or attacker-selected kernel destination in the
matched body. The direct `BL` caller index has no entries for either function,
consistent with a vtable or table-driven lifecycle route.

## Reachability and verdict

AppleUSBDeviceNCM is a USB networking driver path, not an app-facing IOKit
external-method table in the repository's sandbox census. Reaching it would
require the physical USB/networking state that the driver manages; no safe
uid-501 input was identified that would distinguish this pairing correction.

**Verdict:** false positive from function pairing, not a new security fix or
regression candidate. It does not add evidence for a UAF, kread, kwrite, or
uid transition. The KRW state remains `kread backend: NONE`, `kwrite backend:
NONE`, `target proof: CLOSED`.
