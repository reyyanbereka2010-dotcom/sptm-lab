# kread/kwrite readiness harness — MiPhone

Target: iPhone14,6 / A15 / iOS 27.0.1 / 24A446.

## Implementation

`JBApp/SSHServer.swift` now exposes `krwprep` with three explicit stages:

- `krwprep sandbox` records uid/euid/gid, the signed entitlement view, an
  app-container read/write round trip, public/denied path behavior, and a
  self-only `vm_read_overwrite` check.
- `krwprep leak [N]` runs the existing decmpfs readback after its xattr gate,
  compares qwords at identical offsets across stored samples, and keeps the
  kread gate closed unless a nonzero kernel-shaped value is stable in every
  sample.
- `krwprep race ipc [seconds] [threads]` runs the bounded notification stress
  that has a surviving process oracle. `race ipc1` remains available for the
  targeted entry-table producer race, but is marked resource-heavy. `race
  sptm` routes to the existing SPTM campaign.

The command always reports `kread backend: NONE` and `kwrite backend: NONE`.
No caller-supplied address is dereferenced and no credential or kernel pointer
is modified.

## Build and device checks

The signed arm64 build installed and launched on MiPhone.

`krwprep sandbox` reported:

```text
uid=501 euid=501 gid=501
own Documents read/write=ok
/var/root=denied errno=1
/private/var/root=denied errno=1
/System/Library=public-read
self vm_read_overwrite kr=0x0 bytes=16
```

`krwprep leak 1` reached the decmpfs gate and produced a fresh readback, but
the strict stability result was:

```text
samples=8 kernel-shaped-qwords=357 stable-same-offset=0
leak verdict: unstable/absent; kread gate remains CLOSED
```

A fresh eight-run replay on the same device was less noisy but reached the
same conclusion:

```text
samples=8 kernel-shaped-qwords=18 stable-same-offset=0
leak verdict: unstable/absent; kread gate remains CLOSED
```

The kernel-shaped values moved between offsets and did not recur at one
nonzero offset across all eight samples.

The live map follow-up also stayed negative: `IOConnectMapMemory64` returned
`0xe00002c2` for ANE memory types 0..64 and for the IMF open types 0..7 with
memory types 0..7. No mapped address or descriptor-backed read was observed.

`krwprep race ipc 2 2` completed:

```text
ops=4000 threads=2
kern_return histogram (5400 calls): kr=0 count=5400
KERN_SUCCESS=5400/5400
survived=yes
```

This is a reachability/stress result, not a kernel-memory primitive.

An earlier smoke invocation exposed a wrapper parsing bug that accidentally
used the default 30-second targeted race. The parser is fixed; the targeted
`ipc1` mode remains separate from the default bounded mode. The two targeted
smoke attempts closed the helper channel without a corresponding system crash
report, so they are recorded as helper/resource failures, not kernel hits.

## Current gate

The phone remains uid 501. No verified kread, kwrite, ucred mutation, or uid-0
transition exists yet. A future backend must add an address-controlled,
before/after proof and pass the same leak and race attribution gates before
stage C can consume it.
