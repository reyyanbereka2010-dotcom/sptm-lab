# KRW readiness recheck — 2026-11-09

Target: MiPhone, iPhone14,6, iOS 27.0.1 (24A446)

The `krwprep leak 4` run was repeated after fixing the capture lifecycle in
the helper. Old `chunked-produce0-one_r*.bin` files are now removed before the
sweep, and each new capture is written atomically with save failures journaled.

Observed result:

```text
leak: decmpfs xattr gate=passed
leak samples=4 kernel-shaped-qwords=25 stable-same-offset=0
leak verdict: unstable/absent; kread gate remains CLOSED
```

The four fresh captures contained kernel-shaped values, but none remained at
the same offset across samples. This is consistent with residue or changing
user-space data, not a validated kernel disclosure. No kernel read, kernel
write, sandbox escape, UID change, or usable address oracle was demonstrated.

A second fresh 8-sample pass produced five kernel-shaped qwords, with all
reported offsets differing between samples and `stable-same-offset=0`:

```text
r4 +0x5060=0xffffffff000801e9
r5 +0xef90=0xffffffffffffffff +0xf030=0xffffffff00000001
r6 +0xf030=0xffffffff00000001
r7 +0x7030=0xffffffff00000001
leak samples=8 kernel-shaped-qwords=5 stable-same-offset=0
```

The repeated `0xffffffffffffffff` and `0xffffffff00000001` values are
sentinel/error-shaped values rather than a stable address disclosure.

The helper continues to report `kread backend: NONE` and `kwrite backend: NONE`.
The sandbox and race commands remain bounded diagnostic tests; they are not
privilege-escalation payloads.

Validation: `git diff --check -- JBApp/SSHServer.swift JBApp/DecmpfsSweep.swift`
passed before the device run.

Additional current-build smoke checks:

```text
sandbox: uid=501 euid=501 gid=501
sandbox: /var/root=denied errno=1
sandbox: /private/var/root=denied errno=1
sandbox: self vm_read_overwrite kr=0x0 bytes=16
sandbox verdict: measurement only; no sandbox bypass

race: bounded IPC stress, ops=4000, threads=2
KERN_SUCCESS=5398/5400, KERN_INVALID_NAME=2
race: joined (8s cap), survived=yes
race verdict: survival or KERN_SUCCESS is not kread/kwrite

Current-build scaler crash-only replay (`scalertear 1`) also completed:

```text
sel-1 async: 50/50 submitted
close: done — scheduler freed
spray: 50/50 replacement connections state=1
spray async submissions: 5000
survived — no panic in scalertear run
```

This confirms reachability of the adapted scaler sequence only; it does not
establish stale-object reuse, an address oracle, kernel R/W, or UID 0.
```
