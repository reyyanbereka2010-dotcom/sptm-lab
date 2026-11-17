#!/usr/bin/env python3
"""Name the changed functions of the stripped iOS core kernel by transferring
names from the matching macOS KDK (same XNU train, full local symbols).

Method: key every macOS KDK release function by the multiset of its instruction
mnemonics, then look up that key among the iOS 24A446 / 24B119 functions built
by `kernel_func_match.build`.  The iOS and macOS kernels are the same source
compiled with the same toolchain, so shared functions collide exactly.

Usage: kdk_ios_names.py [--top N] [--json OUT]
"""
import argparse
import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import kdk_symbol_keys as KK  # noqa: E402
import cross_branch_patch_match as CB  # noqa: E402
import kdk_paths as KP  # noqa: E402

KDK, KDKSYM = KP.paths("2672")


def kdk_key_names():
    d = open(KDK, "rb").read()
    segs = KK.macho_segments(d)
    tx = segs.get("__TEXT_EXEC") or segs["__TEXT"]
    names = KK.kdk_names(KDKSYM)
    addrs = sorted(a for a in names if tx[0] <= a < tx[0] + tx[1])
    bykey = collections.defaultdict(set)
    for i, a in enumerate(addrs):
        end = addrs[i + 1] if i + 1 < len(addrs) else tx[0] + tx[1]
        if end <= a or end - a > 0x8000:
            continue
        o = KK.va_to_off(segs, a)
        if o is None:
            continue
        k, n = KK.key_of(d[o:o + (end - a)], a)
        if n >= 8:
            bykey[k].add(names[a])
    return bykey


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default=None)
    ap.add_argument("--aligned", action="store_true",
                    help="name only the iOS 24A446->24B119 changed functions")
    args = ap.parse_args()

    bykey = kdk_key_names()
    print("KDK named keys: %d" % len(bykey))
    A, B, a_by_key, changed, ins, dele = CB.ios_align()
    a_key = {f[0]: f[2] for f in A}
    b_key = {f[0]: f[2] for f in B}
    b_by_key = {}
    for st, en, k, n in B:
        b_by_key.setdefault(k, []).append(st)

    def name(k):
        v = bykey.get(k)
        if v and len(v) == 1:
            return next(iter(v))
        return None

    rows = []
    n_named_a = n_named_b = 0
    for f in A:
        if name(f[2]):
            n_named_a += 1
    for f in B:
        if name(f[2]):
            n_named_b += 1
    print("iOS A named %d / %d ; iOS B named %d / %d"
          % (n_named_a, len(A), n_named_b, len(B)))

    for a in sorted(changed):
        b = changed[a]
        na = name(a_key[a])
        nb = name(b_key[b])
        rows.append({"ios_a": a, "ios_b": b, "name_a": na, "name_b": nb})
    both = [r for r in rows if r["name_a"] or r["name_b"]]
    print("changed iOS functions with at least one KDK name: %d / %d"
          % (len(both), len(rows)))
    for r in rows:
        if r["name_a"] or r["name_b"]:
            print("  %x %-46s -> %x %-46s" % (r["ios_a"], r["name_a"] or "?",
                                              r["ios_b"], r["name_b"] or "?"))
    if args.json:
        json.dump(rows, open(args.json, "w"), indent=1)
        print("[written %s]" % args.json)


if __name__ == "__main__":
    main()
