#!/usr/bin/env python3
"""named_delta_report.py — named triage of the 24A446 -> 24B119 core-kernel delta.

Uses the mnemonic-multiset symbol transfer (`sym_transfer_macos.py`, output
`lab/tmp_work/sym_map_24A446.json` / `..._24B119.json`) plus the A->B function
pairing from `cross_branch_patch_match.ios_align()`.

Two questions:

1. Do the two independently-named kernels agree? For every A->B pair where both
   sides were named, the names must be identical. Agreement rate is the
   correctness measure for the transfer; disagreement is a matcher failure and
   is reported, not hidden.
2. Of the changed pairs, which are named, and which of those add a type/tag
   check, a bounds compare, or touch a copy endpoint? These are the candidate
   rows for CVE-2026-112606 (type confusion), narrowed to names the binary can
   prove.

    ~/pwnenv/bin/python lab/kc/named_delta_report.py [--json OUT]
"""
import argparse
import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

MAP_A = os.path.join(ROOT, "lab/tmp_work/sym_map_24A446.json")
MAP_B = os.path.join(ROOT, "lab/tmp_work/sym_map_24B119.json")

COPT = ("copyin", "copyout", "uiomove", "mbuf", "sbuf", "copyinstr", "copyoutstr")
TYPEISH = ("type", "tag", "class", "isa", "kind", "validate")


def load(path):
    with open(path) as f:
        return {int(k): v for k, v in json.load(f)["names"].items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default=None)
    args = ap.parse_args()

    import cross_branch_patch_match as CB

    A, B, _bykey, changed, inserted, deleted = CB.ios_align()
    na, nb = load(MAP_A), load(MAP_B)

    b_end = {st: en for st, en, _k, _n in B}
    agree = disagree = both = 0
    rows = []
    for a_st, b_st in changed.items():
        an, bn = na.get(a_st), nb.get(b_st)
        if an is None or bn is None:
            continue
        both += 1
        if an == bn:
            agree += 1
        else:
            disagree += 1
            rows.append(("DISAGREE", hex(a_st), an, bn))
    print("named pairs: %d, agree %d (%.1f%%), disagree %d"
          % (both, agree, 100.0 * agree / max(1, both), disagree))

    named_changed = [(a_st, b_st, na[a_st]) for a_st, b_st in changed.items()
                     if a_st in na]
    print("changed pairs: %d, changed pairs with an A-side name: %d"
          % (len(changed), len(named_changed)))

    cop = [r for r in named_changed if any(t in r[2].lower() for t in COPT)]
    typ = [r for r in named_changed if any(t in r[2].lower() for t in TYPEISH)]
    print("named changed touching a copy endpoint: %d %s"
          % (len(cop), [(hex(a), n) for a, _b, n in cop][:8]))
    print("named changed with a type-ish name: %d %s"
          % (len(typ), [(hex(a), n) for a, _b, n in typ][:8]))

    print("\nnamed changed functions (first 40):")
    for a_st, b_st, nm in sorted(named_changed, key=lambda r: r[2])[:40]:
        print("  A 0x%x -> B 0x%x  %s" % (a_st, b_st, nm))

    if args.json:
        os.makedirs(os.path.dirname(args.json), exist_ok=True)
        with open(args.json, "w") as f:
            json.dump({"pairs_both_named": both, "agree": agree,
                       "disagree": disagree,
                       "changed": len(changed),
                       "changed_named": len(named_changed),
                       "changed_named_rows": [
                           {"a": hex(a), "b": hex(b), "name": n}
                           for a, b, n in sorted(named_changed, key=lambda r: r[0])],
                       "disagreements": rows}, f, indent=1)
        print("\nwrote %s" % args.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
