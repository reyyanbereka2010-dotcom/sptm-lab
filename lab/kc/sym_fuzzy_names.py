#!/usr/bin/env python3
"""sym_fuzzy_names.py — third-tier name transfer: fuzzy match instead of exact
mnemonic multiset, so functions that were *changed* can still inherit a name.

The exact-key transfer (`sym_transfer_macos.py`) cannot name a changed function:
its instruction multiset differs from the macOS original by exactly the fix.
This pass keeps the same name source (a macOS arm64e nlist) but scores candidate
pairs by

    score = cosine(mnemonic histogram) * shape_similarity(operand-masked text)

with candidate generation through a mnemonic-bigram inverted index, and accepts a
pair only at score >= 0.92 with an instruction-count ratio inside [0.85, 1.18]
and a clear margin over the runner-up.

    ~/pwnenv/bin/python lab/kc/sym_fuzzy_names.py \
        --mac /System/Library/Kernels/kernel.release.t8142 \
        --ios lab/kc/kernel-24A446.decompressed \
        --json lab/tmp_work/sym_fuzzy_24A446.json
"""
import argparse
import collections
import difflib
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

import mac_kernel_diff as M  # noqa: E402
import sym_transfer_macos as T  # noqa: E402

RARE = 400          # bigrams seen in more macOS functions than this are dropped
MIN_SHARED = 6      # a candidate must share this many rare bigrams
MIN_SCORE = 0.92


def mac_index(path, min_insns=6, max_span=0x4000):
    data = open(path, "rb").read()
    segs = T.mac_segments(data)
    vm, _vsz, fo, fsz = segs["__TEXT_EXEC"]
    names = T.mac_symbols(path)
    addrs = sorted(a for a in names if vm <= a < vm + fsz)
    rows = []
    for i, a in enumerate(addrs):
        end = addrs[i + 1] if i + 1 < len(addrs) else vm + fsz
        if end <= a or end - a > max_span:
            continue
        code = data[fo + (a - vm):fo + (end - vm)]
        key, n, hist = M.mnem_hist(code, a)
        if n < min_insns:
            continue
        rows.append({"name": T.norm(names[a]), "n": n, "hist": hist,
                     "shape": T.shape(code, a), "big": _bigrams(code, a)})
    return rows


def _bigrams(code, start):
    seq = []
    for ins in M.disasm_all(M.MD, code, start):
        seq.append(ins.mnemonic)
    return ["%s>%s" % (seq[i], seq[i + 1]) for i in range(len(seq) - 1)]


def cosine(h1, h2, n1, n2):
    if not h1 or not h2:
        return 0.0
    small, big = (h1, h2) if len(h1) <= len(h2) else (h2, h1)
    dot = sum(c * big.get(m, 0) for m, c in small.items())
    return dot / math.sqrt(n1 * n2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mac", required=True)
    ap.add_argument("--ios", required=True)
    ap.add_argument("--json", default=None)
    args = ap.parse_args()

    mac = mac_index(args.mac)
    big_freq = collections.Counter()
    for r in mac:
        for b in set(r["big"]):
            big_freq[b] += 1
    inv = collections.defaultdict(list)
    for i, r in enumerate(mac):
        for b in set(r["big"]):
            if big_freq[b] <= RARE:
                inv[b].append(i)
    print("mac: %d candidates, %d indexable bigrams" % (len(mac), len(inv)))

    funcs, _syms = M.build(args.ios)
    ios_data = open(args.ios, "rb").read()
    segs = M.segments(ios_data, M.fileset_entry(ios_data, "com.apple.kernel"))
    i_vm, _v, i_fo, _f = next(s[1:] for s in segs if s[0] == "__TEXT_EXEC")

    named, rejected = {}, 0
    for st, en, _key, n, hist in funcs:
        body = ios_data[i_fo + (st - i_vm):i_fo + (en - i_vm)]
        big = _bigrams(body, st)
        shared = collections.Counter()
        for b in set(big):
            for i in inv.get(b, ()):
                shared[i] += 1
        cands = [(-c, i) for i, c in shared.items() if c >= MIN_SHARED]
        if not cands:
            continue
        cands.sort()
        i_shape = None
        best = []
        for _c, i in cands[:24]:
            r = mac[i]
            ratio = n / float(r["n"])
            if not (0.85 <= ratio <= 1.18):
                continue
            cos = cosine(hist, r["hist"], n, r["n"])
            if cos < 0.90:
                continue
            if i_shape is None:
                i_shape = T.shape(body, st)
            sim = difflib.SequenceMatcher(None, i_shape, r["shape"]).quick_ratio()
            best.append((cos * sim, r["name"]))
        if not best:
            continue
        best.sort(reverse=True)
        if best[0][0] >= MIN_SCORE and (len(best) == 1 or best[0][0] - best[1][0] >= 0.03):
            named[st] = best[0][1]
        else:
            rejected += 1

    print("ios: functions %d, fuzzy-named %d (%.1f%%), rejected at margin %d"
          % (len(funcs), len(named), 100.0 * len(named) / max(1, len(funcs)),
             rejected))

    if args.json:
        os.makedirs(os.path.dirname(args.json), exist_ok=True)
        with open(args.json, "w") as f:
            json.dump({"meta": {"mac": args.mac, "ios": args.ios,
                                "method": "cosine(hist)*shape, >=0.92, margin 0.03",
                                "ios_functions": len(funcs), "named": len(named)},
                       "names": {str(a): nm for a, nm in sorted(named.items())}},
                      f, indent=0)
        print("wrote %s" % args.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
