#!/usr/bin/env python3
"""Call-target delta for an A<->B function pair (stripped kernel).

Churn-immune view of what changed: extract the multiset of `bl` targets from
each side, resolve each target to the owning function in ITS OWN build, label
that function with the literals it references, and print the added (B-only) and
removed (A-only) calls.  A newly added call on the COW path is the strongest
signal short of a full dataflow analysis.

Usage:
  cow_call_delta.py <A_kc> <A_va> <B_kc> <B_va>
"""
import bisect
import collections
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
from cow_region_align import load_window  # noqa: E402
from delta_string_fingerprint import KernelStrings  # noqa: E402
import funcstarts  # noqa: E402


def load_starts(path):
    data = open(path, "rb").read()
    _, _, starts = funcstarts.decode(data, "com.apple.kernel")
    return sorted(starts)


def calls_of(kcpath, va, starts):
    funcs, vm = load_window(kcpath, va, va + 8)
    f = funcs[0]
    c = collections.Counter()
    for ins in f["insns"]:
        if ins.mnemonic == "bl":
            t = ins.op_str.strip()
            if t.startswith("#"):
                try:
                    c[int(t[1:], 16)] += 1
                except ValueError:
                    pass
    return c, f


def owner(starts, va):
    i = bisect.bisect_right(starts, va) - 1
    return starts[i] if i >= 0 else None


def label(ks, st):
    try:
        ss = ks.fingerprint(st)
    except Exception:
        return "?"
    ss = [s.replace("\n", " ")[:60] for s in ss[:2]]
    return " | ".join(ss) if ss else "(no strings)"


def main():
    A_kc, A_va, B_kc, B_va = sys.argv[1], int(sys.argv[2], 0), sys.argv[3], int(sys.argv[4], 0)
    sA, sB = load_starts(A_kc), load_starts(B_kc)
    cA, fA = calls_of(A_kc, A_va, sA)
    cB, fB = calls_of(B_kc, B_va, sB)
    ka, kb = KernelStrings(A_kc), KernelStrings(B_kc)
    print(f"A {A_va:#x}: {fA['n']} insns, {sum(cA.values())} bl")
    print(f"B {B_va:#x}: {fB['n']} insns, {sum(cB.values())} bl")

    def group(counter, starts, ks, tag):
        groups = collections.Counter()
        sample = {}
        for t, n in counter.items():
            o = owner(starts, t)
            groups[o] += n
            sample.setdefault(o, t)
        print(f"\n{tag} call targets (grouped by function):")
        for o, n in sorted(groups.items(), key=lambda x: -x[1]):
            print(f"   x{n:2d}  0x{o:x}  [{label(ks, o)}]")

    group(cA, sA, ka, "A")
    group(cB, sB, kb, "B")

    # set delta on owner functions
    oA = collections.Counter()
    for t, n in cA.items():
        oA[owner(sA, t)] += n
    oB = collections.Counter()
    for t, n in cB.items():
        oB[owner(sB, t)] += n
    print("\n== owner-set delta:")
    print("A owners:", " ".join(f"{o:#x}x{oA[o]}" for o in sorted(oA)))
    print("B owners:", " ".join(f"{o:#x}x{oB[o]}" for o in sorted(oB)))


if __name__ == "__main__":
    main()
