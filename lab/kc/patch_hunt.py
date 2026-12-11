#!/usr/bin/env python3
"""Rank every kext in a kernelcache by how SURGICAL its change is between builds.

The idea. A security fix between two builds touches very little: a gate, a
bounds check, a refcount, a flag. A feature release touches dozens of functions.
So the kexts that changed in only a handful of functions are the ones worth
reading, and within them the changed functions are the patch.

This produces the ranked worklist for a version-diff driven vulnerability hunt:
find the surgical fixes, then read each one to learn what it closed.

Method (cheap, O(n) per kext -- no difflib over instruction lists):
  * split each kext's __TEXT_EXEC.__text at every ARM64e `bti c` prologue,
  * canonicalise each function with kext_func_diff.canon_insns (absolute VM
    addresses folded to (section, offset) so the same code hashes identically
    at a different address),
  * hash each function,
  * compare the two hash multisets: functions only-in-old, only-in-new, and
    identical-in-both.

A kext with 3 changed functions out of 1300 scores 0.998 similarity and is a
patch. A kext with 400 changed functions out of 1300 is a feature.

Usage:
  patch_hunt.py <old.decompressed> <new.decompressed> [--out PATH]
                [--min-funcs N] [--top N]
"""
import argparse
import hashlib
import json
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dart_kext_analyze import find_fileset_entries          # noqa: E402
from kext_func_diff import (canon_insns, get_section,       # noqa: E402
                            kext_sections, split_functions)


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def fingerprint(data, name):
    """{function_hash: [index, ...]} plus text size, or None."""
    try:
        _n, sections, _rng = kext_sections(data, name)
    except SystemExit:
        return None
    taddr, text = get_section(data, sections, "__TEXT_EXEC", "__text")
    if not text:
        taddr, text = get_section(data, sections, "__TEXT", "__text")
    if not text:
        return None
    hashes = []
    for _off, body in split_functions(text):
        insns = canon_insns(body, taddr + _off, sections)
        h = hashlib.sha1("\n".join(insns).encode()).hexdigest()
        hashes.append(h)
    return hashes, len(text)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("old")
    ap.add_argument("new")
    ap.add_argument("--out", default="results/patch_hunt.json")
    ap.add_argument("--top", type=int, default=40)
    ap.add_argument("--min-funcs", type=int, default=20,
                    help="ignore kexts with fewer functions than this "
                         "(tiny shims produce noise ratios)")
    args = ap.parse_args(argv)
    if kcimage is not None:
        kcimage.guard_pair(args.old, args.new)

    old = open(args.old, "rb").read()
    new = open(args.new, "rb").read()
    names = []
    for _fo, _vm, nm in find_fileset_entries(old):
        names.append(nm)
    print(f"old : {args.old}")
    print(f"new : {args.new}")
    print(f"kexts in old: {len(names)}", flush=True)

    rows = []
    for i, nm in enumerate(names):
        if i % 25 == 0:
            print(f"  ...{i}/{len(names)}", flush=True)
        a = fingerprint(old, nm)
        b = fingerprint(new, nm)
        if not a or not b:
            rows.append({"kext": nm, "status": "missing-in-one-build"})
            continue
        ha, la = a
        hb, lb = b
        ca, cb = Counter(ha), Counter(hb)
        common = sum((ca & cb).values())
        total = max(len(ha), len(hb), 1)
        rows.append({
            "kext": nm,
            "funcs_old": len(ha),
            "funcs_new": len(hb),
            "byte_delta": lb - la,
            "identical": common,
            "changed_old": len(ha) - common,
            "changed_new": len(hb) - common,
            "changed_total": (len(ha) - common) + (len(hb) - common),
            "similarity": round(common / total, 4),
            "status": "ok",
        })

    ok = [r for r in rows if r["status"] == "ok"
          and max(r["funcs_old"], r["funcs_new"]) >= args.min_funcs]
    ok.sort(key=lambda r: (r["changed_total"], -r["similarity"]))
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w") as f:
        json.dump({"old": args.old, "new": args.new, "rows": rows}, f, indent=1)

    print(f"\n=== most SURGICAL changes ({len(ok)} kexts >= {args.min_funcs} funcs)")
    print(f"{'changed':>8} {'similar':>8} {'dbytes':>8} {'funcs':>7}  kext")
    for r in ok[:args.top]:
        print(f"{r['changed_total']:8d} {r['similarity']:8.4f} "
              f"{r['byte_delta']:8d} {r['funcs_old']:7d}  {r['kext']}")
    print(f"\nwritten: {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
