# MiPhone device-side recheck — 2026-11-09

Device: MiPhone, iPhone SE (3rd generation) / iPhone14,6 / A15, iOS 27.0.1
build 24A446.  CoreDevice reported the phone as `unavailable`, but the
already-running SPBY Helper remained reachable through the existing USB
`iproxy` tunnel on localhost:2224.

## Baseline

- `id`: `uid=501(mobile) euid=501(mobile) gid=501(mobile)`.
- `uname -a`: Darwin 27.0.0, `RELEASE_ARM64_T8110`.
- `krwprep status`: target proof CLOSED; kread backend NONE; kwrite backend
  NONE; `/var/root` and `/private/var/root` denied with errno 1.
- `selftest`: 14/14 bridge cases passed.

## Bounded readiness checks

`krwprep leak 3` passed the xattr gate and produced 97 kernel-shaped qwords,
but `stable-same-offset=0` across three fresh captures.  Verdict: unstable or
absent; the kread gate remains CLOSED.

`krwprep race ipc 30 4` completed with 21,488/21,488 `KERN_SUCCESS`, the
process survived, and no kernel abort was observed.  This is an IPC survival
result, not kread/kwrite evidence.

## Scaler driver pass

`probe AppleM2ScalerCSCDriver` opened service `0x610b` at type 0 and closed it
successfully.  `scalerfuzz` completed all 12 declared-shape selectors without a
crash or helper loss:

```text
sel 0  -> 0xe00002c7
sel 1  -> 0xe00002f0
sel 2  -> 0xe00002c7
sel 3  -> 0xe00002c7
sel 4  -> 0xe00002c2
sel 5  -> 0x00000000
sel 6  -> 0xe00002e2
sel 7  -> 0x00000001
sel 8  -> 0xe00002c2
sel 9  -> 0xe00002bd
sel 10 -> 0x00000000
sel 11 -> 0x00000000
```

The direct device-side recheck found no controlled address change, kernel read,
kernel write, credential mutation, panic, or uid-0 transition.
