# Kernel agent spec (design — **not shipped**)

This document describes the **planned** lockdown peer for `sptm_jb.py`. Nothing here runs on stock iOS today. The service name `com.apple.sptm-jb.staging` in `sptm_jb.py` is a placeholder only.

## Purpose

Provide **kernel-context** execution and **SPTM bypass kwrite/kread** so stages B–E in `sptm_jb.py` are meaningful:

| Stage | Needs from agent |
|-------|------------------|
| B | Execute stage-B payload in kernel; write `PAYLOAD_MAGIC` to scratch or return it |
| C | `KernelElevator` kwrite32 ucred; optional JPEG ent patches; `SPTM_SPAWN_SHELL` |
| D | Persist re-enable patch; `SPTM_CLEANUP` |
| E | Bootstrap to `/var/jb` with real CS/launchd patches |

## Wire protocol (already shared with SPBY Helper)

32-byte header + optional data + 8-byte status — see `sptm_jb.py` / `JBApp/Agent.swift` message IDs. **Same bytes**; different privilege on the handler side.

## Minimum viable agent

1. **Injection / residency** — out of scope for this doc; must be operator-supplied (research-only).
2. **Scratch region** — at least 4096 B for payload + ucred VA slot (`getProc` reads scratch[8..16]).
3. **Primitives**
   - `updatePte` / map helpers → real SPTM bypass write path
   - `kwrite32`/`kread64` used by `KernelElevator` and stage D/E
4. **Lockdown** — register `STAGING_SERVICE` or equivalent RPC; **not** port 5350 in app sandbox.

## Explicit non-goals

- Pretending the SPBY Helper app is this agent
- Documenting “install staging stub on phone” without shipping code
- JIT RX in app process as stage B success

## Re-open checklist

Mark the agent “shipped” only when:

1. Lockdown `python3 sptm_jb.py --stage B` (no `--app-host`) returns magic **and** `getProc` returns non-zero ucred VA from kernel navigation, **or**
2. Stage C reaches **`uid=0`** over lockdown without app-host.

Until then: `docs/OPERATIONAL_TRUTH.md`.

## Host mock (protocol only)

```sh
python3 lab/staging_mock_server.py --port 5352 &
python3 sptm_jb.py --app-host 127.0.0.1 --app-port 5352 --stage B
python3 test_staging_mock.py
```

See `kernel_agent/IMPLEMENTATION_CHECKLIST.md`. The mock is **not** a kernel agent.
