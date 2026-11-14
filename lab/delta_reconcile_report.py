#!/usr/bin/env python3
"""Summarize the 24A446 -> 24B119 candidate reconciliation artifacts."""

from __future__ import annotations

import collections
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
BASELINE = ROOT / "lab/tmp_work/candidate_triage.json"
FINAL = ROOT / "lab/tmp_work/final_triage.json"
OUT = ROOT / "results/delta_reconciliation_2026-11-11.md"


def main():
    baseline = json.loads(BASELINE.read_text())
    final = json.loads(FINAL.read_text())
    by_a = {row["ios_a"]: row for row in baseline}

    verdicts = collections.Counter(row["verdict"] for row in final)
    movements = collections.Counter(
        (by_a[row["ios_a"]]["verdict"], row["verdict"]) for row in final
    )
    classes = collections.Counter(row["klass"] for row in baseline)
    subsystems = collections.Counter(row["subsystem"] for row in baseline)
    named_a = sum(bool(row.get("name_a")) for row in baseline)
    named_b = sum(bool(row.get("name_b")) for row in baseline)
    source_hits = sum(bool(row.get("files")) for row in baseline)
    no_identity = sum(
        not row.get("name_a") and not row.get("name_b") and not row.get("files")
        for row in baseline
    )
    a_fix = sum(row.get("fixref") == "A==fix" for row in baseline)
    b_fix = sum(row.get("fixref") == "B==fix" for row in baseline)

    out = [
        "# 24A446 → 24B119 kernel-delta reconciliation",
        "",
        f"Inputs: `{BASELINE.relative_to(ROOT)}` and `{FINAL.relative_to(ROOT)}`. "
        "The final file is the output of `candidate_matrix.py`, `candidate_triage.py`, "
        "`elimination_verify.py`, `pair_repair.py`, and `final_triage.py`.",
        "",
        "## Counts",
        "",
        f"- Rows: **{len(final)}**.",
        f"- Final verdicts: **{', '.join(f'{k}={v}' for k, v in verdicts.most_common())}**.",
        f"- Baseline → final movements: **{', '.join(f'{a}->{b}={n}' for (a, b), n in movements.items() if a != b) or 'none'}**.",
        f"- Baseline classes: **{', '.join(f'{k}={v}' for k, v in classes.most_common())}**.",
        "",
        "## Identity and source evidence",
        "",
        "| Evidence | Count | Meaning |",
        "|---|---:|---|",
        f"| A-side KDK/transferred symbol | {named_a} | symbol-backed on A side; not proof of same-function pairing |",
        f"| B-side KDK/transferred symbol | {named_b} | symbol-backed on B side; not proof of same-function pairing |",
        f"| A mnemonic key equals fixed KDK reference | {a_fix} | A body already matches the fixed reference; pairing may be wrong |",
        f"| B mnemonic key equals fixed KDK reference | {b_fix} | B body matches the fixed reference |",
        f"| Source-file literal hit | {source_hits} | heuristic source attribution, not a verified function identity |",
        f"| Neither symbol nor source-file hit | {no_identity} | **uncertain**; stripped/match-only evidence |",
        "",
        "The repository's independent pairing report additionally identifies 16 "
        "demonstrable ordinal mispairs and 12 alignment-suspect rows. Those rows are "
        "not silently treated as same-function patches. The final pass left 32 rows "
        "unresolved after pairing repair and escalated 87 previously eliminated rows "
        "whose independent re-test found a real change; neither category is proof of "
        "a vulnerability.",
        "",
        "## Final verdict distribution by subsystem",
        "",
        "| Final verdict | Subsystem | Count |",
        "|---|---|---:|",
    ]
    final_sub = collections.Counter(
        (row["verdict"], by_a[row["ios_a"]]["subsystem"]) for row in final
    )
    for (verdict, subsystem), count in sorted(final_sub.items()):
        out.append(f"| {verdict} | {subsystem} | {count} |")

    out += [
        "",
        "## Interpretation",
        "",
        "- `plausible=2` is the existing `_ipc_port_dnnotify` / `IOSKMapper::free` "
        "pair, both excluded as 84495 sites by the later source audit.",
        "- `escalated=87` means the delta is real enough to retain for review, not "
        "that it has an app-reachable destination/value pair.",
        "- `unresolved=182` is the honest residual set. Rows without a verified symbol "
        "or exact source mapping remain uncertain and are not suitable for a device "
        "primitive claim.",
        "- The 426-row reconciliation contains no proof of kernel R/W, KASLR defeat, "
        "credential mutation, or uid 0.",
    ]
    OUT.write_text("\n".join(out) + "\n")
    print(f"rows={len(final)}")
    print("final=" + " ".join(f"{k}={v}" for k, v in verdicts.most_common()))
    print("named_a=%d named_b=%d source_hits=%d no_identity=%d" %
          (named_a, named_b, source_hits, no_identity))
    print("a_fix=%d b_fix=%d" % (a_fix, b_fix))
    print("wrote=%s" % OUT)


if __name__ == "__main__":
    main()
