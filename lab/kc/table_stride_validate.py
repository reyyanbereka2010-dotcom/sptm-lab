#!/usr/bin/env python3
"""Annotate a kctriage dispatch-table census with each table's *real* stride.

Why: the 0x18 scan of `kctriage.py` is looser than the old 0x20/0x28 scan and
admits false positives, so it cannot be compared against the old census as-is.
The dominant false positive is an array of 8-byte function pointers (a vtable /
thunk table, real stride 8) read as a 0x18 dispatch table: its `fn` values come
out 8 bytes apart with a small period (e.g. IOSurface `__const` @0x80788e8,
period 13).

Test used. For a genuine `IOExternalMethodDispatch` (stride 0x18) or
`...Dispatch2022` (stride 0x28) array, the words at +0 are handler pointers but
the words at +8/+0x10 (the scalar counts) are small integers, so only ~1/stride
of the 8-byte words in the span decode into the *owning kext's* __text. For a
dense 8-byte pointer array essentially every word does. Measure that fraction.

  frac = (# 8-byte words in span decoding into owning kext __text) / (# words)

  frac <= 0.55            -> consistent with a real dispatch table
  frac >= 0.80            -> dense 8-byte pointer array: artifact
  in between              -> ambiguous, flagged

`fn_step8` = fraction of consecutive table entries whose `fn` differs by exactly
+8 (the thunk-array signature); `period` = smallest repeat period of the entry
tuple (a table that is really N entries copied twice reports period N).

Usage:
  table_stride_validate.py <kernel.decompressed> <census.json> [--json OUT]
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kext_callers import kext_regions          # noqa: E402
from method_table import u64                   # noqa: E402

BASE = 0xFFFF_FFF0_0700_4000

TUPLE_FIELDS = ("fn", "scalarIn", "structIn", "scalarOut", "structOut")


def text_ranges(regions):
    out = {}
    for f0, f1, va, kn, sn in regions:
        if not sn.endswith("__text"):
            continue
        lo, hi = va, va + (f1 - f0)
        out[kn] = (min(out[kn][0], lo), max(out[kn][1], hi)) if kn in out else (lo, hi)
    return out


def annotate(data, regions, tables):
    text = text_ranges(regions)
    for t in tables:
        kn = t["kext"]
        stride = t["stride"]
        va = t["va"]
        n = t["n"]
        fo = va - BASE
        tlo, thi = text.get(kn, (0, 0))

        span = stride * n
        words = span // 8
        dense = 0
        for i in range(words):
            w = u64(data, fo + 8 * i)
            if w == 0:
                continue
            target = BASE + (w & 0xFFFFFFFF)
            if tlo <= target < thi:
                dense += 1
        t["frac_in_text"] = round(dense / words, 3) if words else 0.0
        if t["frac_in_text"] >= 0.80:
            t["artifact"] = "dense-8byte-ptr-array"
        elif t["frac_in_text"] <= 0.55:
            t["artifact"] = None
        else:
            t["artifact"] = "ambiguous"

        # fn_step8 signature
        fns = [e["fn"] for e in t["entries"]]
        step8 = sum(1 for a, b in zip(fns, fns[1:]) if b - a == 8)
        t["fn_step8"] = round(step8 / (len(fns) - 1), 3) if len(fns) > 1 else 0.0

        # smallest repeat period of the entry tuple
        period = n
        for p in range(1, n):
            if all(tuple(t["entries"][i][f] for f in TUPLE_FIELDS)
                   == tuple(t["entries"][i + p][f] for f in TUPLE_FIELDS)
                   for i in range(n - p)):
                period = p
                break
        t["period"] = period
        t["real_entries"] = period
    return tables


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kernel")
    ap.add_argument("census")
    ap.add_argument("--json", default=None)
    args = ap.parse_args(argv)

    data = open(args.kernel, "rb").read()
    regions = kext_regions(data)
    doc = json.load(open(args.census))
    tables = annotate(data, regions, doc["tables"])

    real = [t for t in tables if t["artifact"] is None]
    art = [t for t in tables if t["artifact"] == "dense-8byte-ptr-array"]
    amb = [t for t in tables if t["artifact"] == "ambiguous"]
    print(f"tables            : {len(tables)}")
    print(f"  stride-consistent: {len(real)}")
    print(f"  dense-ptr array  : {len(art)}")
    print(f"  ambiguous        : {len(amb)}")
    print(f"selectors (real)   : {sum(t['real_entries'] for t in real)}")
    print(f"selectors (all)    : {sum(t['real_entries'] for t in tables)}")
    print()
    print("dense-array artifacts (dropped):")
    for t in sorted(art, key=lambda t: -t["n"]):
        print(f"  {t['kext']:46s} @{t['va']:#x} n={t['n']:4d} frac={t['frac_in_text']} period={t['period']}")
    if args.json:
        doc["tables"] = tables
        json.dump(doc, open(args.json, "w"), indent=1)
        print(f"\nwrote {args.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
