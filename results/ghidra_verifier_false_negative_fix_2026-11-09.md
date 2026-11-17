# Ghidra-lead verifier correction — IPC Site-2 scan

## Defect

`lab/kc/verify_ghidra_leads.py` used a backward-only instruction-context
helper when checking a target function. When the target was the function
entry, the verifier saw only the entry instruction and never inspected the
following `csel` and raw `str [x12]` instructions. It therefore reported
`bug_shape=False` for the known A-side IPC request-table consumer.

## Fix

Added a bounded forward disassembly helper and used it for Site-2 verification.
The existing backward helper remains unchanged for call-site context and
pre-call checks.

## Corrected static result

The 24A446 verifier now reports:

```text
Site2 0xfffffff00a215050: bound_cmp=True csel_dst=x10 store_via_x12_not_csel=True => bug_shape=True
sibling_475c 0xfffffff00a21475c: bound_cmp=True csel_dst=x11 store_via_x12_not_csel=True => bug_shape=True
```

This confirms the A-side raw-slot access shape already documented in the
instruction-level IPC audit. It does not establish an attacker-controlled
`ie_request` value, arbitrary address/value control, kernel R/W, or uid 0.

## Validation

- `/tmp/sptm-capstone-venv/bin/python lab/kc/verify_ghidra_leads.py` completed.
- `git diff --check` passed.
- The on-device corrected `ipc1race 30 6` run still survived 44 actual
  entry-table growth windows with uid/euid/gid `501/501/501` and both KRW
  backends closed.
