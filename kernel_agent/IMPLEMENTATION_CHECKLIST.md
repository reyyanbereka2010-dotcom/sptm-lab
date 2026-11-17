# Kernel agent implementation checklist

Use this when building the real agent. Until every **Required for stage C** item is done, do not claim root or kern rw.

## Enforced now (2026-11-12)

- [x] A backend is armed only after `lab/krw_validate.py` returns
      `KREAD_VERIFIED` (`arm_kernel_rw()` sets `backend.verified`).
      `SPTMBypass.has_kernel_rw` requires it, so `KernelElevator` and stages
      C/D refuse an attached-but-unproven backend, including the host mock
      that fabricates `0xDEADBEEFCAFE0000|addr`.
- [ ] Run the gate against the device once a primitive exists:
      `python3 lab/krw_validate.py --app-host <iphone> --offsets-json <kc_offsets output>`
      — it must reach `KREAD_VERIFIED` before stage C is meaningful.

## Required for stage B (kernel exec proof)

- [ ] Code runs in **kernel context** (injection/residency path documented out-of-repo or in private tree)
- [ ] `SPTM_PAYLOAD_EXEC` executes stage-B bytes; returns `PAYLOAD_MAGIC` (`0x53504259`) from **kernel**, not userspace stub
- [ ] Optional: stage-B extended payload writes **ucred VA** to scratch `[8..16]`; `getProc` (`0x00`) returns non-zero

## Required for stage C (root)

- [ ] `SPTM_QUERY_LAYOUT` / `SPTM_TXM_HANDOFF` succeed per `SPTMBypass.open_call_gate()` in `sptm_jb.py`
- [ ] `SPTM_UPDATE_PTE` implements **kread64** (arg3 `0x100|8`) and **kwrite32/64** used by `KernelElevator.elevate()`
- [ ] After elevation, `getuid()==0` on device (not magic readback alone)
- [ ] `SPTM_SPAWN_SHELL` optional but wired if documented

## Required for stage D / E

- [ ] Persistent kwrite for re-enable site (`--persist-addr`)
- [ ] Bootstrap write under `/var/jb` + CS/launchd patches per `sptm_tweak.py`

## Lockdown transport

- [ ] Service registered as `com.apple.sptm-jb.staging` (or update `STAGING_SERVICE` + docs together)
- [ ] Same 32-byte header + 8-byte reply as `JBApp/Agent.swift`

## Host verification (before device)

```sh
python3 lab/staging_mock_server.py --port 5352 &
python3 sptm_jb.py --app-host 127.0.0.1 --app-port 5352 --stage B
# mock returns magic only — still NOT kernel
```

With `--simulate-kern` the mock fakes kwrite for **driver unit tests only**; never ship that flag to operators.
