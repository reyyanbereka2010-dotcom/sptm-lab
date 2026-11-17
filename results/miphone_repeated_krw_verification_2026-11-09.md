# MiPhone repeated KRW verification — 2026-11-09

Target: iPhone SE (3rd generation), `iPhone14,6`, A15/T8110, iOS 27.0.1
build `24A446`. The existing SPBY Helper was reached through the authorized
USB `iproxy` tunnel; no install, reboot, or kernel-debugger operation was used.

## Device repetitions

Three sequential rounds ran the same bounded set:

```text
id
uid0
krwprep status
krwprep leak 3
krwprep race ipc 8 4
probe AppleM2ScalerCSCDriver
scalerfuzz
```

Stable observations in all three rounds:

- `id`: `uid=501(mobile) euid=501(mobile) gid=501(mobile)`.
- `uid0`: `setuid(0)` returned `EPERM`; the process remained uid 501.
- `krwprep status`: target proof `CLOSED`, kread backend `NONE`, kwrite
  backend `NONE`; the sandbox denied `/var/root` and
  `/private/var/root` with errno 1.
- Leak samples: `stable-same-offset=0` in every run. The number of
  kernel-shaped qwords varied (`8`, `1`, and `27`), which is inconsistent
  with a stable disclosure and leaves the kread gate closed.
- IPC race: each run completed `17480` calls with `17477` `KERN_SUCCESS` and
  `3` `KERN_INVALID_NAME`; the helper survived and no kernel abort was
  observed. This is an IPC survival result, not a memory primitive.
- Scaler: service `0x610b` opened and closed successfully. All 12 declared
  shape selectors returned the same status vector in each round:
  `c7,f0,c7,c7,c2,0,e2,1,c2,bd,0,0`.

## Tooling audit

The existing backend boundary correctly rejects the app sentinel
`ERR_NO_KERNEL_PRIMITIVE`, rejects non-success write statuses, and refuses
to run the elevator without an explicitly attached backend. The payload pin
and tamper checks also pass.

One reliability bug was fixed in `sptm_payload.py`: `str_imm` and `ldr_imm`
previously silently truncated misaligned, negative, oversized, or unsupported
offsets; `build_launchd_env_patch` accepted embedded NULs; and a negative NOP
count silently produced an empty patch. These inputs now fail closed, with
coverage in `test_payload_guards.py`.

Repository-wide discovery completed with `68` tests passing. The legacy
`test_sptm_payload.py` and `test_stage_e.py` are executable assertion scripts,
not unittest cases; both were also run directly and passed.

## Verdict

This pass does **not** verify kernel read, kernel write, credential mutation,
or uid 0. It raises confidence that the current MiPhone path is a diagnostic
surface with false-positive-resistant reporting, not a working KRW backend.
