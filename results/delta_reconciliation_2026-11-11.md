# 24A446 → 24B119 kernel-delta reconciliation

Inputs: `lab/tmp_work/candidate_triage.json` and `lab/tmp_work/final_triage.json`. The final file is the output of `candidate_matrix.py`, `candidate_triage.py`, `elimination_verify.py`, `pair_repair.py`, and `final_triage.py`.

## Counts

- Rows: **426**.
- Final verdicts: **unresolved=182, deprioritized=124, escalated=87, eliminated=31, plausible=2**.
- Baseline → final movements: **unresolved->eliminated=2, eliminated->escalated=87, eliminated->unresolved=32**.
- Baseline classes: **codegen=116, unknown=89, bounds=85, behavioral=82, lifetime=54**.

## Identity and source evidence

| Evidence | Count | Meaning |
|---|---:|---|
| A-side KDK/transferred symbol | 73 | symbol-backed on A side; not proof of same-function pairing |
| B-side KDK/transferred symbol | 13 | symbol-backed on B side; not proof of same-function pairing |
| A mnemonic key equals fixed KDK reference | 73 | A body already matches the fixed reference; pairing may be wrong |
| B mnemonic key equals fixed KDK reference | 13 | B body matches the fixed reference |
| Source-file literal hit | 156 | heuristic source attribution, not a verified function identity |
| Neither symbol nor source-file hit | 196 | **uncertain**; stripped/match-only evidence |

The repository's independent pairing report additionally identifies 16 demonstrable ordinal mispairs and 12 alignment-suspect rows. Those rows are not silently treated as same-function patches. The final pass left 32 rows unresolved after pairing repair and escalated 87 previously eliminated rows whose independent re-test found a real change; neither category is proof of a vulnerability.

## Final verdict distribution by subsystem

| Final verdict | Subsystem | Count |
|---|---|---:|
| deprioritized | mach-ipc | 1 |
| deprioritized | network | 38 |
| deprioritized | skywalk | 7 |
| deprioritized | task/proc | 4 |
| deprioritized | tty | 3 |
| deprioritized | unknown | 62 |
| deprioritized | vfs | 3 |
| deprioritized | vm | 6 |
| eliminated | iokit | 1 |
| eliminated | network | 3 |
| eliminated | skywalk | 1 |
| eliminated | unknown | 23 |
| eliminated | vfs | 1 |
| eliminated | vm | 2 |
| escalated | iokit | 33 |
| escalated | mach-ipc | 1 |
| escalated | network | 8 |
| escalated | skywalk | 3 |
| escalated | task/proc | 4 |
| escalated | unix-socket | 1 |
| escalated | unknown | 31 |
| escalated | vfs | 3 |
| escalated | vm | 3 |
| plausible | iokit | 1 |
| plausible | mach-ipc | 1 |
| unresolved | iokit | 8 |
| unresolved | mach-ipc | 1 |
| unresolved | network | 21 |
| unresolved | skywalk | 16 |
| unresolved | task/proc | 5 |
| unresolved | tty | 2 |
| unresolved | unix-socket | 2 |
| unresolved | unknown | 111 |
| unresolved | vm | 16 |

## Interpretation

- `plausible=2` is the existing `_ipc_port_dnnotify` / `IOSKMapper::free` pair, both excluded as 84495 sites by the later source audit.
- `escalated=87` means the delta is real enough to retain for review, not that it has an app-reachable destination/value pair.
- `unresolved=182` is the honest residual set. Rows without a verified symbol or exact source mapping remain uncertain and are not suitable for a device primitive claim.
- The 426-row reconciliation contains no proof of kernel R/W, KASLR defeat, credential mutation, or uid 0.
