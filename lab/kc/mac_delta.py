#!/usr/bin/env python3
"""Diff two Kernel Debug Kit kernels by symbol name.

Both KDK kernels carry full local symbols, so no address matching is needed:
for every name present in either build, compare the multiset of per-function
mnemonic keys.  A name whose key multiset differs was recompiled with a real
code change between the two builds; a name present in only one build was
added or removed.

This gives a precise macOS-side version delta (e.g. 27.0.1 -> 27.2), which is
the macOS analogue of the striped iOS kernel delta used by ios_272_intersect.

Usage:
  mac_delta.py --k0 <kernel.release.t8142> --k0-syms <dSYM binary> \
               --k1 <kernel.release.t8142> --k1-syms <dSYM binary> \
               [--json OUT]
"""
import argparse
import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, ROOT)

import ios_mac_match as IM  # noqa: E402


def by_name(km):
    out = collections.defaultdict(list)
    for a, n in km.names.items():
        out[n].append(km.key(a))
    return {n: sorted(v) for n, v in out.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--k0", required=True)
    ap.add_argument("--k0-syms", required=True)
    ap.add_argument("--k1", required=True)
    ap.add_argument("--k1-syms", required=True)
    ap.add_argument("--json", default=os.path.join(ROOT, "lab/tmp_work/mac_delta.json"))
    args = ap.parse_args()

    k0 = IM.MacKernel(args.k0, args.k0_syms)
    k1 = IM.MacKernel(args.k1, args.k1_syms)
    n0 = by_name(k0)
    n1 = by_name(k1)
    print("k0 funcs=%d names=%d | k1 funcs=%d names=%d"
          % (len(k0.starts), len(n0), len(k1.starts), len(n1)), flush=True)

    out = {}
    stats = collections.Counter()
    for name in sorted(set(n0) | set(n1)):
        if name not in n0:
            st = "added"
        elif name not in n1:
            st = "removed"
        elif n0[name] == n1[name]:
            st = "same"
        else:
            st = "changed"
        stats[st] += 1
        if st != "same":
            out[name] = st
    json.dump(out, open(args.json, "w"), indent=1, sort_keys=True)
    print("stats:", dict(stats), "->", args.json)
    print("changed+added+removed names:", len(out))


if __name__ == "__main__":
    main()
