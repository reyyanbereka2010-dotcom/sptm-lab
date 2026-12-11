#!/usr/bin/env python3
"""
[INPUT]: depends on the JSON files written by lab/kc/patch_hunt_semantic.py, one
         per adjacent build pair.
[OUTPUT]: exports load_steps(), main(); prints a kext x build-step similarity
          matrix so the step where a reachable kext changed is visible at once.
[POS]: reporting layer of the version-diff hunt. patch_hunt_semantic answers
       "how much did each kext change in one pair"; this composes the pairs into
       a chain so a fix can be attributed to the build that introduced it.

Usage:
  reach_matrix.py --step LABEL=PATH.json [--step ...] [--kext SUBSTR ...]
"""

import argparse
import json
import os
import sys


def load_steps(specs):
    """[(label, {kext: row})] from a list of 'LABEL=path.json' strings."""
    out = []
    for s in specs:
        label, _, path = s.partition("=")
        if not path:
            raise SystemExit(f"bad --step {s!r}; want LABEL=path.json")
        rows = json.load(open(path))["rows"]
        out.append((label, {r["kext"]: r for r in rows if r.get("status") == "ok"}))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--step", action="append", required=True)
    ap.add_argument("--kext", action="append", default=[],
                    help="substring filter; default is every kext in step 1")
    a = ap.parse_args(argv)

    steps = load_steps(a.step)
    labels = [s[0] for s in steps]
    names = list(steps[0][1])
    if a.kext:
        names = [n for n in names
                 if any(k.lower() in n.lower() for k in a.kext)]

    w = max(len(l) for l in labels) + 2
    print("similarity per step (higher = less changed)")
    print(f"{'kext':<58}" + "".join(f"{l:>{w}}" for l in labels))
    for n in names:
        cells = []
        for _label, rows in steps:
            r = rows.get(n)
            cells.append("    --" if r is None else f"{r['similarity']:>{w}.4f}")
        print(f"{n:<58}" + "".join(cells))

    print("\nchanged function counts per step")
    print(f"{'kext':<58}" + "".join(f"{l:>{w}}" for l in labels))
    for n in names:
        cells = []
        for _label, rows in steps:
            r = rows.get(n)
            cells.append("    --" if r is None else f"{r['changed_total']:>{w}}")
        print(f"{n:<58}" + "".join(cells))


if __name__ == "__main__":
    main()
