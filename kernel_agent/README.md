# Kernel agent (not shipped)

This directory holds **design and host-side test tooling** for the planned in-kernel peer of `sptm_jb.py`. Nothing here runs on a stock iPhone as kernel code.

| Doc | Purpose |
|-----|---------|
| `../docs/KERNEL_AGENT_SPEC.md` | Goals, stages B–E, success criteria |
| `../docs/OPERATIONAL_TRUTH.md` | What is **not** true today |
| `IMPLEMENTATION_CHECKLIST.md` | Work items before lockdown `--stage C` can be real |
| `../lab/staging_mock_server.py` | **Host-only** wire-protocol mock (not kernel exec) |

Lockdown service name (placeholder): `com.apple.sptm-jb.staging` in `sptm_jb.py`.
