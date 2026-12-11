#!/usr/bin/env python3
"""Name every A<->B changed pair (and inserts/deletes) in a window by the
literals each function references (delta_string_fingerprint.KernelStrings).

Usage:
  cow_name_pairs.py <A_kc> <B_kc> <pairs.json>
"""
import json
import sys
import os

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
from delta_string_fingerprint import KernelStrings  # noqa: E402


def main():
    A_kc, B_kc, pairs_json = sys.argv[1], sys.argv[2], sys.argv[3]
    d = json.load(open(pairs_json))
    pairs, a_only, b_only = d["pairs"], d["a_only"], d["b_only"]
    ka, kb = KernelStrings(A_kc), KernelStrings(B_kc)

    print("== changed pairs (key differs)")
    for r in sorted(pairs, key=lambda x: x["b"]):
        if r["key_same"]:
            continue
        sa = ka.fingerprint(r["a"])
        sb = kb.fingerprint(r["b"])
        print(f"\nA {r['a']:#x} ({r['a_n']}) -> B {r['b']:#x} ({r['b_n']}) "
              f"sim={r['ratio']} br+{r['branchish']}")
        print("  A strings: " + " | ".join(s.replace(chr(10), ' ')[:90] for s in sa[:6]))
        print("  B strings: " + " | ".join(s.replace(chr(10), ' ')[:90] for s in sb[:6]))

    print("\n== A-only (deleted)")
    for r in a_only:
        sa = ka.fingerprint(r["start"])
        print(f"\nA {r['start']:#x} ({r['n']})")
        print("  A strings: " + " | ".join(s.replace(chr(10), ' ')[:90] for s in sa[:6]))
    print("\n== B-only (inserted)")
    for r in b_only:
        sb = kb.fingerprint(r["start"])
        print(f"\nB {r['start']:#x} ({r['n']})")
        print("  B strings: " + " | ".join(s.replace(chr(10), ' ')[:90] for s in sb[:6]))


if __name__ == "__main__":
    main()
