#!/usr/bin/env python3
"""rewrite_pair.py — pair wholly-rewritten functions by their caller context.

Mnemonic-sequence pairing fails on functions that were rewritten wholesale: their code
differs everywhere, so no ratio threshold helps. But such a function keeps its *callers*,
and most callers are unchanged — and unchanged functions are exactly pairable A↔B by
mnemonic tuple, and exactly nameable by the KDK.

So: map each changed B function to the set of its callers expressed as A-side entries
(via the identical-pair table), and look for an A function with the same caller set. That
is an identity channel that survives a total rewrite.

    ~/pwnenv/bin/python lab/kc/rewrite_pair.py [--top N] [--filter vm]
"""
import argparse
import bisect
import collections
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import capstone  # noqa: E402
import indirect_calls as IC  # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
MD.skipdata = True
A = "lab/kc/kernel-24A446.decompressed"
B = "lab/kc/kernel-24B119.decompressed"


def build(path):
    """{entry: (seq, callees set, callers set)} plus the entry list."""
    img = IC.Image(path=path)
    funcs = {}
    for seg, vm, fo, fs, _s in IC.segments(img.data, img.ks):
        if seg != "__TEXT_EXEC":
            continue
        blob = img.data[fo:fo + fs]
        cur = None
        seq = []
        calls = []          # bl/b targets (addresses)
        for t in MD.disasm(blob, vm):
            if t.mnemonic == "pacibsp":
                if cur is not None and seq:
                    funcs[cur] = [tuple(seq), calls, set()]
                cur = t.address
                seq, calls = [], []
                continue
            if cur is None or t.mnemonic == ".byte":
                continue
            if t.mnemonic in ("bl", "b") and t.op_str.startswith("#0x"):
                calls.append(int(t.op_str[1:], 16))
            seq.append(t.mnemonic)
        if cur is not None and seq:
            funcs[cur] = [tuple(seq), calls, set()]
        break
    ents = sorted(funcs)
    for e in ents:                                  # resolve callees -> entries, fill callers
        seq, calls, _c = funcs[e]
        tgt = set()
        for t in calls:
            i = bisect.bisect_right(ents, t) - 1
            if i >= 0 and ents[i] != e:
                tgt.add(ents[i])
                funcs[ents[i]][2].add(e)
        funcs[e][1] = tgt
    return funcs, ents


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=20)
    ap.add_argument("--filter", default="")
    args = ap.parse_args()

    fa, ea = build(A)
    fb, eb = build(B)
    names = json.load(open("lab/tmp_work/kdk_names_24A446.json"))

    # identical pairs must be established B -> A: a B function whose mnemonic tuple
    # exists on the A side IS that A function (unchanged code).
    seq2a = {}
    for e in ea:
        seq2a.setdefault(fa[e][0], e)
    ident_b2a = {}
    for b in eb:
        a = seq2a.get(fb[b][0])
        if a is not None:
            ident_b2a[b] = a
    ident_a2b = {a: b for b, a in ident_b2a.items()}

    changed_b = [e for e in eb if e not in ident_b2a]
    print("A functions %d  B functions %d  identical pairs %d  changed B %d"
          % (len(ea), len(eb), len(ident_a2b), len(changed_b)))

    # caller-context index on the A side: frozenset(callers) -> [A entries]
    ctx_a = collections.defaultdict(list)
    for a in ea:
        ctx_a[frozenset(fa[a][2])].append(a)

    rows = []
    for b in changed_b:
        mapped = {ident_b2a[c] for c in fb[b][2] if c in ident_b2a}
        if not mapped:
            continue
        for a in ctx_a.get(frozenset(mapped), []):
            if a == b:
                continue
            rows.append((a, b, mapped, len(fa[a][0]), len(fb[b][0])))
    print("rewrite-aware candidate pairs (identical caller context): %d" % len(rows))

    def show(a, b, mapped, na, nb):
        cn = sorted({names.get(hex(c), "0x%x" % c) for c in mapped})
        print("  A 0x%-12x (%4d) <-> B 0x%-12x (%4d)  callers=%d %s"
              % (a, na, b, nb, len(mapped), cn[:6]))

    hits = 0
    for a, b, mapped, na, nb in rows:
        cn = " ".join(names.get(hex(c), "") for c in mapped)
        if args.filter and args.filter not in cn:
            continue
        show(a, b, mapped, na, nb)
        hits += 1
        if hits >= args.top:
            break
    if not hits:
        print("  (no candidate matched filter %r; showing the largest caller contexts)" % args.filter)
        for a, b, mapped, na, nb in sorted(rows, key=lambda r: -len(r[2]))[:args.top]:
            show(a, b, mapped, na, nb)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
