#!/usr/bin/env python3
"""Intersect the iOS A->B kernel delta with a pure macOS version delta.

Inputs:
  --names  output of `ios_mac_match.py --ios <A> --addr-key ios_a` (iOS rows
           that received a macOS symbol name)
  --macdelta  output of `mac_delta.py` (name -> added/changed/removed)

A row survives when its macOS name changed in the *same* version window as
the iOS delta (for the 24A446->24B119 pair that is macOS 27.0.1->27.2).  That
rules out the large 26.7.2->27.0 drift that a 26.7.2-based intersection cannot
distinguish, leaving the co-shipped fix set.

Usage:
  ios_mac_delta_intersect.py --names lab/tmp_work/ios_a_mac_names.json \
      --macdelta lab/tmp_work/mac_delta.json [--json OUT]
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, ROOT)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--names", required=True)
    ap.add_argument("--macdelta", required=True)
    ap.add_argument("--json", default=os.path.join(ROOT, "lab/tmp_work/ios_mac_delta_intersect.json"))
    ap.add_argument("--all", action="store_true", help="print same-named rows too")
    args = ap.parse_args()

    rows = json.load(open(args.names))
    delta = json.load(open(args.macdelta))

    sel = []
    named = 0
    for r in rows:
        name = r.get("mac_name")
        st = delta.get(name) if name else None
        if name:
            named += 1
        rec = dict(r)
        rec["mac_delta"] = st
        sel.append(rec)

    hits = [r for r in sel if r["mac_delta"] in ("changed", "added")]
    ios_only = [r for r in hits if not r.get("both_branch")]
    ios_only.sort(key=lambda r: (r.get("klass") or "", -r.get("net", 0)))

    json.dump(sel, open(args.json, "w"), indent=1)
    print("rows=%d named=%d mac-delta-hits=%d ios-only-hits=%d -> %s"
          % (len(rows), named, len(hits), len(ios_only), args.json))
    print("\n== iOS-only rows whose macOS counterpart changed in the same window ==")
    for r in ios_only:
        print("%x->%x %-46s %-9s net=%-5d %-8s s=%.3f  %s"
              % (r["ios_a"], r["ios_b"], (r.get("mac_name") or "-")[:46],
                 r.get("klass"), r.get("net", 0), r["mac_delta"],
                 r.get("mac_score", 0.0), (r.get("why") or "")[:70]))
    if args.all:
        print("\n== all hits (incl. shared) ==")
        for r in sorted(hits, key=lambda r: (r.get("klass") or "", -r.get("net", 0))):
            print("%x->%x %-46s %-9s both=%-5s %-8s net=%-5d"
                  % (r["ios_a"], r["ios_b"], (r.get("mac_name") or "-")[:46],
                     r.get("klass"), r.get("both_branch"), r["mac_delta"], r.get("net", 0)))


if __name__ == "__main__":
    main()
