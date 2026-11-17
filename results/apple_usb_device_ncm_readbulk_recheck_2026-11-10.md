# AppleUSBDeviceNCM read/command path recheck — A15 / 24A446 → 24B119

## Scope

This pass follows the remaining short AppleUSBDeviceNCM delta after correcting
the teardown-function pairing artifact. It is static and non-destructive: no
USB traffic, malformed device input, crash pressure, kernel-memory access, or
credential change was used.

## Pair and callers

The inventory row is:

```text
A446  0xfffffff00948d01c  (171 instructions)
B119  0xfffffff0094c74cc  (239 instructions)
```

A446 direct callsites are:

```text
0xfffffff0094889ac  bulkReadCompleteGated tail/callback path
0xfffffff00948cff8  handleLinkChangeGated tail/callback path
```

The A446 body uses the NCM object in `x0`, reads object fields around
`+0x128`, `+0x148`, `+0x158`, `+0x160`, `+0x17c`, `+0x1f0`, and `+0x204`,
and calls authenticated methods through the object's vtable. Its stores update
object-local counters and state; the data sent to the internal callback is
assembled from those fields and stack records.

The B119 body adds an object-associated identity check (`x1` versus the value
at `object+0x138`) and a bounded command dispatch around the `0x82..0x8a`
range, with a separate fixed `0x43` case. The remaining cases load state from
the object and call authenticated object methods. B119 also adds more explicit
state/flag gates before the same class of internal updates.

## Sink and reachability assessment

Neither body shows a user pointer becoming a kernel destination, a user-sized
copy into an object, a `copyout`, or an indirect call whose target is derived
from user data. The apparent indices are fixed protocol command values or
driver-owned state; the storage targets are fixed fields of the authenticated
NCM object. The callers are USB/NCM completion and link-state paths, not an
app-facing IOKit external-method table.

This is therefore a driver-state validation/refactoring delta. It may reflect
robustness hardening for a malformed or unexpected USB/NCM state transition,
but the diff does not establish an old-build OOB, UAF, information disclosure,
or arbitrary kernel write.

## Verdict

**No kread or kwrite candidate.** The path requires USB/NCM driver state and
does not expose a safe uid-501 distinguishing input on MiPhone. A device run
would require malformed or synthetic USB traffic and would not answer the KRW
question, so none was performed. The evidence remains `kread backend: NONE`,
`kwrite backend: NONE`, and `target proof: CLOSED`.
