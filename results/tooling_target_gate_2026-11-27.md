<!--
[INPUT]: installed reverse-engineering checker, the A446/B156 kernelcache
        artifacts, Python interpreter module checks, and a literal default-path
        scan over lab/kc Python helpers.
[OUTPUT]: current tooling readiness, missing dependencies, stale-target risks,
          and the invocation boundary for the 24A446-to-24B156 campaign.
[POS]: host-only intake receipt for the security-firm workflow. It does not
       classify a kernel lead or authorize device activity.
-->

# Tooling and target gate — 2026-11-27

## Scope

This receipt covers host-side preparation for the iOS 27.0.1 `24A446` versus
iOS 27.2.1 `24B156` campaign. It does not contact MiPhone, install software,
flash firmware, or run a bug trigger.

## Pinned artifacts

| Image | Path | SHA-256 | File type |
|---|---|---|---|
| 24A446 | `/path/to/sptm-lab/lab/kc/kernel-24A446.decompressed` | `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71` | Mach-O 64-bit arm64e |
| 24B156 | `/path/to/sptm-lab/.analysis/27.2.1_24B156/kernel-24B156.decompressed` | `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4` | Mach-O 64-bit arm64e |
| 24B156 extracted source | `/path/to/sptm-lab/.analysis/27.2.1_24B156/verified_extract/24B156__iPhone14,6/kernelcache.release.iPhone14,6` | checked as Mach-O 64-bit arm64e | extracted IPSW artifact |

The local IPSW and extracted B156 kernel already exist. No duplicate download
or firmware operation is needed.

## Reverse-engineering checker

The installed checker is:

`/Users/USER/.codex/plugins/cache/claude-cowork/reverse-engineering/2.2.3/skills/reverse-engineering/scripts/check_tools.py`

Invocation:

`python3 <checker> --task ios`

The pre-run and post-run checks both exited `0` and reported `4/5` iOS tools:

- available: `plutil`, `codesign`, `otool`, `lipo`;
- absent: `class-dump`.

The missing `class-dump` tool does not block the current kernelcache-only
ARM64 disassembly. It blocks only Objective-C header extraction tasks.

## Python environment

| Interpreter | Capstone | NumPy | fontTools |
|---|---|---|---|
| `/usr/bin/python3` | 5.0.7 | missing | missing |
| `/opt/homebrew/bin/python3` | 5.0.7 | 2.5.4 | missing |

`python3` resolves to `/opt/homebrew/bin/python3`. Use that interpreter for
Capstone and NumPy-dependent helpers. The PDF/font generator remains blocked
until `fontTools` is installed; this receipt does not install it.

## Stale-target scan

The literal scan over `lab/kc/*.py` found helpers that mention one or more of
`kernel-24B119`, `24B119`, `24C5037i`, or `/Users/USER`. Examples include:

`kernel_func_align.py`, `kernel_func_match.py`, `kext_delta_scan.py`,
`kext_idxstore_delta.py`, `syscall_surface.py`, `guard_store_scan.py`,
`wkdm_dump.py`, `func_divergence.py`, `m2s_ab_compare.py`,
`kext_delta_scan_24C5037i.py`, `jpeg_override_disasm.py`, and
`jpeg_methodtable_scan.py`.

These files are not proof of a defect. They are target-selection hazards. A
current run must pass the exact A446 and B156 paths as explicit arguments or
use a wrapper whose inputs are recorded in its receipt. `24B119` is an
intermediate comparison only. `24C5037i` is outside this campaign unless a
separate task selects it. `/Users/USER` is an invalid placeholder on this
machine.

## Gate result

The environment is ready for explicit-path, host-only kernelcache analysis.
The environment is not ready for fontTools-dependent PDF corpus generation or
for trusting helper defaults without an input-path audit. Tool failures and
stale-target matches remain execution findings, not security verdicts.

