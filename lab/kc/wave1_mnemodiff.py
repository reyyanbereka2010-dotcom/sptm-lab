#!/usr/bin/env python3
"""wave1_mnemodiff.py — mnemonic-multiset diff of named kernel functions.

For two raw kernelcaches' KDK name chains, pair functions by symbol name and
compare their mnemonic multisets. A mnemonic multiset is register-allocation
and address independent, so it changes only when the *shape* of the function
changes (an added/removed compare, branch, load, or copy). This is the robust
signal for "an added bound" that a raw instruction diff drowns in code motion.

  wave1_mnemodiff.py <A> <B> [substr-filter]
"""
import json
import sys
import collections

NC = "/private/var/folders/pk/svbtr4r914q3cry634c3p_v80000gn/T/opencode/namechain/"
KB = 0xfffffff007004000

SIDES = {
    "23E254": ("lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5",
               "names_chain.json", "funcs_23E254.json"),
    "23F77": ("lab/kc/26.5/23F77__iPhone17,5/kernelcache.release.iPhone17,5",
              "names_23F77.json", "funcs_23F77.json"),
    "24A446": ("lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5",
               "names_a446_full.json", "funcs_a446.json"),
}

import capstone  # noqa: E402
MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)


def load(key):
    path, nf, ff = SIDES[key]
    d = open(path, "rb").read()
    nm = {int(k): v for k, v in json.load(open(NC + nf)).items()}
    fs = json.load(open(NC + ff))
    ends = {f["start"]: f["end"] for f in fs}
    byname = {}
    for a, n in nm.items():
        byname.setdefault(n, a)
    return d, byname, ends


def men(insns):
    c = collections.Counter(i.mnemonic for i in insns)
    return c


def body(d, ends, va):
    end = ends.get(va)
    if end is None or end - va > 0x4000 or end <= va:
        end = va + 0x1000
    return d[va - KB:end - KB]


def main():
    a = sys.argv[1]
    b = sys.argv[2]
    filt = sys.argv[3] if len(sys.argv) > 3 else None
    da, na, ea = load(a)
    db, nb, eb = load(b)
    common = sorted(set(na) & set(nb))
    print("common named funcs: %d" % len(common))
    rows = []
    for name in common:
        if filt and filt not in name:
            continue
        ia = list(MD.disasm(body(da, ea, na[name]), na[name]))
        ib = list(MD.disasm(body(db, eb, nb[name]), nb[name]))
        if not ia or not ib:
            continue
        ca, cb = men(ia), men(ib)
        if ca == cb:
            continue
        # mnemonic-level delta
        added = cb - ca
        removed = ca - cb
        delta = sum(added.values()) + sum(removed.values())
        rows.append((delta, name, len(ia), len(ib), added, removed))
    rows.sort(reverse=True)
    print("changed-shape funcs: %d\n" % len(rows))
    for delta, name, la, lb, add, rem in rows:
        print("%4d  %-46s A n=%d B n=%d  +%s  -%s" %
              (delta, name, la, lb,
               dict(add.most_common(6)), dict(rem.most_common(6))))


if __name__ == "__main__":
    main()
