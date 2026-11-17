# Scaler and AppleSPU small-lead recheck — 2026-11-09

Target: iPhone SE (3rd generation), `iPhone14,6`, A15/T8110, iOS 27.0.1,
build `24A446`; authorized USB helper path, uid 501.

## Static disposition

The remaining AppleALSColorSensor/AppleSPUCT709 `instance_vtable` rows were
inspected at their reported targets. The apparent stores are:

- `0xfffffff00a92fb1c`: acquire/release bookkeeping around an authenticated
  indirect callback; stores are the per-thread lock owner and recursion count
  at object-relative offsets `+0x18` and `+0x20`.
- `0xfffffff00a92f6bc`: the same lock/refcount pattern, plus replacement of a
  callback/object field at `+0x20`; the destination is derived from the
  already-held object, not caller data.
- `0xfffffff009a23e7c`: IOHID-family construction; stores newly allocated
  internal objects into `self+0xc0`, `self+0xa8`, `self+0xa0`, then into fields
  of that newly allocated object. No user-supplied address or length reaches
  the stores.

These are false positives for arbitrary kernel writes: they are synchronization,
reference/lifetime, and constructor state updates.

## Device reachability

`probe -methods AppleSPUCT709 2` opened the type-2 connection, but selectors
0–39 were all `kIOReturnBadArgument`. The live scaler checks then returned the
same exact vector as prior repetitions:

```text
sel 0 c7, 1 f0, 2 c7, 3 c7, 4 c2, 5 0,
sel 6 e2, 7 1, 8 c2, 9 bd, 10 0, 11 0
```

`scalerprops` accepted the bounded nil/dither-0/dither-3/hist-bins-8 cases;
their 16 KiB destination canaries remained unchanged. Invalid dither, histogram,
and type-3 property shapes returned `kIOReturnBadArgument` with no source copy.

The other openable AppleSPU type-2 classes were also swept over selectors 0–39:
`AppleSPUHIDDriver`, `AppleSPUMesaDriver`, `AppleSPUCT709`, and
`AppleSPUButtonDriver` all opened successfully and returned
`kIOReturnBadArgument` for every tested selector/shape.

After the checks: `uid=501/euid=501/gid=501`, `krwprep` target proof remained
CLOSED, and both kread and kwrite backends remained NONE.

A final bounded integrity pass then ran `selftest` (14/14), `krwprep leak 3`,
and `krwprep race ipc 8 4`. The leak pass produced zero kernel-shaped qwords
and zero stable offsets; the IPC stress completed 17,480 calls with 17,478
successes and 2 invalid names, survived, and produced no kernel abort. Identity
remained uid 501 and the KRW gate stayed closed.

## Verdict

Scaler remains a reachable but bounded IOSurfaceAccelerator client; AppleSPU
and ALS rows do not add an arbitrary kernel store. No kernel read, kernel write,
credential mutation, or uid-0 transition was demonstrated.
