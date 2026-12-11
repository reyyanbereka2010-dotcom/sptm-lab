#!/usr/bin/env python3
"""Backward reachability: shortest chain from a syscall/MIG/trap root to a target
core-kernel function, using /tmp/wave1_reach_<tag>.json.

Usage: wave1_chain.py <target_va> [tag]
"""
import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
T = "/private/var/folders/pk/svbtr4r914q3cry634c3p_v80000gn/T/opencode/namechain"
NAMES = {int(k): v for k, v in json.load(open(os.path.join(T, "names_chain.json"))).items()}


def main():
    tgt = int(sys.argv[1], 0)
    tag = sys.argv[2] if len(sys.argv) > 2 else "23E254__iPhone17_5"
    rc = json.load(open("/tmp/wave1_reach_%s.json" % tag))
    depth = {int(k, 16): v for k, v in rc["depth"].items()}
    fwd = {int(k, 16): [int(x, 16) for x in v] for k, v in rc["callees"].items()}
    rev = collections.defaultdict(list)
    for u, vs in fwd.items():
        for v in vs:
            rev[v].append(u)

    def nm(v):
        return NAMES.get(v, hex(v))

    print("target %#x %s  depth=%s" % (tgt, nm(tgt), depth.get(tgt, "-")))
    # BFS from target backward to depth 0
    prev = {tgt: None}
    dq = collections.deque([tgt])
    root = None
    while dq:
        u = dq.popleft()
        if depth.get(u, 99) == 0:
            root = u
            break
        for p in rev.get(u, []):
            if p not in prev:
                prev[p] = u
                dq.append(p)
    if root is None:
        print("  no all-direct path to a root")
        return
    chain = []
    x = root
    while x is not None:
        chain.append(x)
        x = prev[x]
    for v in chain:
        print("  %s%#x %s" % ("-> " if v != root else "ROOT ", v, nm(v)))


if __name__ == "__main__":
    main()
