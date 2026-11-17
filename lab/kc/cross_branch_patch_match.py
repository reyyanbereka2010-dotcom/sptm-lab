#!/usr/bin/env python3
"""Cross-branch patch intersection.

The 27.2 fix train shipped to two XNU branches: iOS 27.x (24A446 -> 24B119)
and macOS 26.7.x (25G241 -> 25G332).  A security fix ported to both branches
should change the *same source function* in both, and the vulnerable (A-side)
code should compile to a very similar instruction-mnemonic multiset on both
platforms.

This tool aligns the iOS pair with the same SequenceMatcher used by
`mac_kernel_diff.py`, then, for every changed macOS function, looks up its
A-side mnemonic key among the iOS A functions.  Only unique matches whose iOS
counterpart also changed are reported.

Caveat: the two advisories share SEVERAL kernel UAFs (65350, 112517, 112516,
112514, 84495), not just 84495, so this intersection is a coarse candidate set
for "changed on both branches", not an 84495 filter.

Usage: cross_branch_patch_match.py [--json OUT]
"""
import argparse
import difflib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import kernel_func_match as K  # noqa: E402
import mac_kernel_diff as M  # noqa: E402

IOS_A = os.path.join(HERE, "kernel-24A446.decompressed")
IOS_B = os.path.join(HERE, "kernel-24B119.decompressed")
MAC_A = os.path.join(os.path.dirname(HERE), "tmp_work/ota_2671/25G241__MacOS/kernelcache.release.Mac17,2_3_4")
MAC_B = os.path.join(os.path.dirname(HERE), "tmp_work/ota_2672/25G332__MacOS/kernelcache.release.Mac17,2_3_4")


def ios_align():
    A = K.build(IOS_A)
    B = K.build(IOS_B)
    sm = difflib.SequenceMatcher(None, [f[2] for f in A], [f[2] for f in B],
                                 autojunk=False)
    changed = {}      # a addr -> b addr
    b_changed = {}    # b addr -> a addr
    inserted = []     # b addrs
    deleted = []      # a addrs
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        for k in range(max(i2 - i1, j2 - j1)):
            a = A[i1 + k] if i1 + k < i2 else None
            b = B[j1 + k] if j1 + k < j2 else None
            if a and b:
                changed[a[0]] = b[0]
                b_changed[b[0]] = a[0]
            elif b:
                inserted.append(b[0])
            elif a:
                deleted.append(a[0])
    a_by_key = {}
    for f in A:
        a_by_key.setdefault(f[2], []).append(f[0])
    return A, B, a_by_key, changed, set(inserted), set(deleted)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default=None)
    args = ap.parse_args()

    A, B, a_by_key, ios_changed, ios_ins, ios_del = ios_align()
    print("iOS: %d -> %d funcs, %d pairs + %d inserts + %d deletes changed"
          % (len(A), len(B), len(ios_changed), len(ios_ins), len(ios_del)))

    MA, _ = M.build(MAC_A)
    MB, _ = M.build(MAC_B)
    sm = difflib.SequenceMatcher(None, [f[2] for f in MA], [f[2] for f in MB],
                                 autojunk=False)
    rows = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        for k in range(max(i2 - i1, j2 - j1)):
            a = MA[i1 + k] if i1 + k < i2 else None
            b = MB[j1 + k] if j1 + k < j2 else None
            rows.append((a, b))
    print("macOS: %d change rows" % len(rows))

    both = []
    for a, b in rows:
        if not a:
            continue
        cand = a_by_key.get(a[2], [])
        if len(cand) != 1:
            continue
        ia = cand[0]
        ib = ios_changed.get(ia)
        ib_key = next((f[2] for f in B if f[0] == ib), None) if ib else None
        both.append({
            "mac_a": a[0], "mac_b": b[0] if b else None,
            "ios_a": ia, "ios_b": ib,
            "mac_insns": (a[3], b[3] if b else 0),
            "ios_insns": next((f[3] for f in A if f[0] == ia), 0),
            "ios_b_insns": next((f[3] for f in B if f[0] == ib), 0) if ib else 0,
            "ios_changed": ib is not None,
            "b_key_equal": (b is not None and ib_key == b[2]),
        })

    matched = [r for r in both if r["ios_changed"]]
    exact = [r for r in matched if r["b_key_equal"]]
    print("macOS changes with a unique iOS A-side mnemonic match: %d" % len(both))
    print("... of which the iOS function also changed: %d" % len(matched))
    print("... and the B-side mnemonic key is identical too: %d" % len(exact))
    for r in matched:
        print("  mac %x->%s  ios %x->%x  insns mac %s  ios %s->%s  bkey=%s"
              % (r["mac_a"], ("%x" % r["mac_b"]) if r["mac_b"] else "del",
                 r["ios_a"], r["ios_b"],
                 r["mac_insns"], r["ios_insns"], r["ios_b_insns"],
                 "same" if r["b_key_equal"] else "diff"))
    if args.json:
        json.dump(matched, open(args.json, "w"), indent=1)
        print("[written %s]" % args.json)


if __name__ == "__main__":
    main()
