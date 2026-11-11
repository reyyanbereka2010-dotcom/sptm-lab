# Scanner evaluation — per-function results

Corpus: 5 positives (documented fixes) + 7 negatives (4 identical, 3 changed-non-fix).

## Per-scanner summary

| scanner | scope | positives localized | mechanism correct | identical neg FP | changed-non-fix FP | changed-non-fix localized |
|---|---|---|---|---|---|---|
| kext_delta_scan.py | all | 5/5 | 2/5 | 0 | 1 | 2/3 |
| blinded_scan.py | all | 0/5 | 0/0 | 0 | 0 | 0/3 |
| guard_store_scan.py | all | 0/5 | 0/0 | 0 | 0 | 0/3 |
| crisp_fixes.py | all | 3/5 | 0/3 | 0 | 0 | 0/3 |
| candidate_matrix.py | kernel | 2/2 | 0/2 | 0 | 1 | 3/3 |
| candidate_triage.py | kernel | 2/2 | 0/2 | 0 | 0 | 3/3 |

## Per-function detail

| function | label | expected | kext_delta_scan | blinded_scan | guard_store_scan | crisp_fixes | candidate_matrix | candidate_triage | patch_hunt |
|---|---|---|---|---|---|---|---|---|---|
| ios-insert-112477 | fix | lifetime | LOC(c) miss(guard) | — | — | LOC(F) n/a(near-identical) | · | · | rank221/251 chg2370 sim0.11 |
| ios-purge-112477 | fix | lifetime | LOC(c) miss(store) | — | — | LOC(F) n/a(near-identical) | · | · | rank221/251 chg2370 sim0.11 |
| ios-purge_virtual-112477 | fix | lifetime | LOC(c) miss(store) | — | — | LOC(F) n/a(near-identical) | · | · | rank221/251 chg2370 sim0.11 |
| kern-msum16-112476 | fix | bounds | LOC(F) ok(bounds) | — | — | — | LOC(c) miss(codegen vs bounds) | LOC(c) klass=deprioritized/v=deprioritized/attr=CVE-2026-112476 | rank250/251 chg11276 sim0.19 |
| kern-madjsum16-112476 | fix | bounds | LOC(F) ok(bounds) | — | — | — | LOC(c) miss(unknown vs bounds) | LOC(c) klass=deprioritized/v=deprioritized/attr=CVE-2026-112476 | rank250/251 chg11276 sim0.19 |
| ios-remove-ctrl | neg-identical | - | — | — | — | — | · | · | rank221/251 chg2370 sim0.11 |
| ios-flagset-ctrl | neg-identical | - | — | — | — | — | · | · | rank221/251 chg2370 sim0.11 |
| ios-dtor-ctrl | neg-identical | - | — | — | — | — | · | · | rank221/251 chg2370 sim0.11 |
| ios-porttable_helper-ctrl | neg-identical | - | — | — | — | — | · | · | rank221/251 chg2370 sim0.11 |
| kern-ipc-reqtable-ctrl | neg-unrelated-changed | - | LOC(F) | — | — | — | LOC(F) | LOC(c) | rank250/251 chg11276 sim0.19 |
| kern-codegen-ctrl-1 | neg-unrelated-changed | - | — | — | — | — | LOC(c) | LOC(c) | rank250/251 chg11276 sim0.19 |
| kern-codegen-ctrl-2 | neg-unrelated-changed | - | LOC(c) | — | — | — | LOC(c) | LOC(c) | rank250/251 chg11276 sim0.19 |

## False negatives (documented fixes missed)

- **kext_delta_scan.py**: none
- **blinded_scan.py**: ios-insert-112477, ios-purge-112477, ios-purge_virtual-112477, kern-msum16-112476, kern-madjsum16-112476
- **guard_store_scan.py**: ios-insert-112477, ios-purge-112477, ios-purge_virtual-112477, kern-msum16-112476, kern-madjsum16-112476
- **crisp_fixes.py**: kern-msum16-112476, kern-madjsum16-112476
- **candidate_matrix.py**: none
- **candidate_triage.py**: none

## False positives (controls flagged)

- **kext_delta_scan.py** flagged-fix: kern-ipc-reqtable-ctrl
- **blinded_scan.py** flagged-fix: none
- **guard_store_scan.py** flagged-fix: none
- **crisp_fixes.py** flagged-fix: none
- **candidate_matrix.py** flagged-fix: kern-ipc-reqtable-ctrl
- **candidate_triage.py** flagged-fix: none

## patch_hunt (kext-level)

- **com.apple.iokit.IOSurface**: rank 221/251, changed_total=2370, similarity=0.1057 (fixes are not surgical at kext granularity because the relink churns most functions).
- **com.apple.kernel**: rank 250/251, changed_total=11276, similarity=0.1852 (fixes are not surgical at kext granularity because the relink churns most functions).

## Scanner notes

- **kext_delta_scan.py** — candidate = changed function that gained >=1 control-flow guard (incl. tbz/tbnz/cbz/cbnz/brk) or a small near-identical change that adds a state-flag store (byte/halfword to a non-stack field); fix-signal = an added unsigned bound branch (b.hi/lo/hs/ls/cs/cc).
- **blinded_scan.py** — candidate = added `ldr R,[R,#imm]` + cmp + branch; register-blind.
- **guard_store_scan.py** — candidate = added guard with a register-indexed *store* in the guarded window (write-primitive shape).
- **crisp_fixes.py** — candidate = near-identical changed pair (ratio>=0.88, <=14 changed insns). Localization tool; makes no mechanism claim.
- **candidate_matrix.py** — candidate = every changed core-kernel pair; class in {lifetime, behavioral, bounds, codegen, unknown}. core-kernel (com.apple.kernel) only.
- **candidate_triage.py** — adds verdict + CVE attribution over candidate_matrix. 'plausible' = cannot be excluded as a UAF fix.
- **patch_hunt.py** — kext-level: ranks whole kexts by how few functions changed (canon_insns hashing). Cannot localize a function; evaluated on the fix kext's rank/similarity.
