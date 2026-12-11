#!/usr/bin/env python3
"""endpoint_anchor_probe.py — can a copy endpoint be anchored on the iOS image
by name transfer alone?

The reachability walk (openable dispatch -> copyout/uiomove) needs the endpoint
addresses first. `copyin`/`copyout`/`uiomove` are exported by the macOS kernel,
so the macOS nlist gives both a body and a name; the question is whether the
iOS body is still the same function.

This probe reports, per endpoint: the macOS instruction count, the best histogram
cosine among iOS functions of comparable size, and the operand-shape similarity
of that best candidate. Histogram cosine alone is not evidence (many kernels
share a mnemonic profile); the shape similarity is the discriminator.

    ~/pwnenv/bin/python lab/kc/endpoint_anchor_probe.py [--json OUT]
"""
import argparse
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

MAC = "/System/Library/Kernels/kernel.release.t8142"
IOS = os.path.join(HERE, "kernel-24A446.decompressed")
WANT = ("_copyout", "_copyin", "_copyoutstr", "_copyinstr", "_uiomove")


def cos(h1, h2):
    d = sum(c * h2.get(m, 0) for m, c in h1.items())
    n1 = math.sqrt(sum(c * c for c in h1.values()))
    n2 = math.sqrt(sum(c * c for c in h2.values()))
    return d / (n1 * n2) if n1 and n2 else 0.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default=None)
    args = ap.parse_args()

    data = open(MAC, "rb").read()
    vm, _vsz, fo, _fsz = T.mac_segments(data)["__TEXT_EXEC"]
    names = T.mac_symbols(MAC)
    addrs = sorted(a for a in names if vm <= a < vm + _fsz)
    prof = {}
    for i, a in enumerate(addrs):
        if names[a] in WANT:
            end = addrs[i + 1] if i + 1 < len(addrs) else vm + _fsz
            code = data[fo + (a - vm):fo + (end - vm)]
            _k, n, hist = M.mnem_hist(code, a)
            prof[T.norm(names[a])] = (n, hist, T.shape(code, a))
    print("mac endpoints profiled: %s" % sorted(prof))

    funcs, _s = M.build(IOS)
    ios = open(IOS, "rb").read()
    segs = M.segments(ios, M.fileset_entry(ios, "com.apple.kernel"))
    i_vm, _iv, i_fo, _if = next(s[1:] for s in segs if s[0] == "__TEXT_EXEC")

    rows = []
    for nm, (n, hist, sh) in sorted(prof.items()):
        best = []
        for st, en, _k, ni, hi in funcs:
            if not (0.6 <= ni / float(n) <= 1.6):
                continue
            c = cos(hist, hi)
            if c < 0.95:
                continue
            best.append((c, st, en))
        best.sort(reverse=True)
        row = {"endpoint": nm, "mac_insns": n, "candidates": [], "verdict": "unmatched"}
        for c, st, en in best[:3]:
            body = ios[i_fo + (st - i_vm):i_fo + (en - i_vm)]
            sim = difflib.SequenceMatcher(None, T.shape(body, st), sh).ratio()
            row["candidates"].append({"va": hex(st), "insns": (en - st) // 4,
                                      "cosine": round(c, 3), "shape": round(sim, 3)})
        if row["candidates"]:
            top = row["candidates"][0]
            if top["shape"] >= 0.90:
                row["verdict"] = "anchored"
                row["va"] = top["va"]
        rows.append(row)
        print("%-11s mac_insns=%-4d %s -> %s"
              % (nm, n, row["verdict"],
                 [(c["va"], c["insns"], c["cosine"], c["shape"]) for c in row["candidates"]]))

    anchored = [r for r in rows if r["verdict"] == "anchored"]
    print("\nanchored %d of %d endpoints" % (len(anchored), len(rows)))
    if args.json:
        os.makedirs(os.path.dirname(args.json), exist_ok=True)
        with open(args.json, "w") as f:
            json.dump({"mac": MAC, "ios": IOS, "rows": rows,
                       "anchored": [r["endpoint"] for r in anchored]}, f, indent=1)
        print("wrote %s" % args.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
