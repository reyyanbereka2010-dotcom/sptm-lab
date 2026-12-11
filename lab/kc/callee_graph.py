#!/usr/bin/env python3
"""callee_graph.py — anchor a core-kernel function on the iOS image by its
neighbours in the call graph, not by its body.

Why
---
`endpoint_anchor_probe.py` shows the body-shape route fails for `copyout`:
histogram cosine 0.975 but operand-shape similarity 0.054, because the iOS and
macOS builds differ in mitigation configuration around user copies. The call
graph survives that: a function that calls the same named helpers in the same
order is the same function, even when its own instruction mix changed.

Method
------
1. For the named side (macOS kernel with nlist) build {va: (end, [callee_vas])}
   by decoding direct `bl` / `b` and mapping each target to the containing
   function.
2. For the unnamed side (iOS) build the same map from `LC_FUNCTION_STARTS`.
3. To name a macOS function F: take its callee names, translate each to an iOS
   VA through the transferred symbol map, keep the ones that resolve, and rank
   iOS functions by
        score = 0.6 * |named_callees ∩ callees(c)| / |named_callees|
              + 0.4 * |callers(c) ∩ named_callers| / |named_callers|
   requiring at least two resolved callees.

Validation
----------
`--validate N` hides the name of N randomly chosen functions that the exact
transfer already names, runs the matcher, and reports top-1 accuracy. That is
the number that decides whether an anchor produced this way may be trusted.

    ~/pwnenv/bin/python lab/kc/callee_graph.py --build
    ~/pwnenv/bin/python lab/kc/callee_graph.py --validate 40
    ~/pwnenv/bin/python lab/kc/callee_graph.py --anchor copyout,uiomove,copyin
"""
import argparse
import bisect
import json
import os
import random
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

import capstone  # noqa: E402
import mac_kernel_diff as M  # noqa: E402
import sym_transfer_macos as T  # noqa: E402

MAC = "/System/Library/Kernels/kernel.release.t8142"
IOS = os.path.join(HERE, "kernel-24A446.decompressed")
CACHE = os.path.join(ROOT, "lab/tmp_work/callee_graph_24A446.json")
NAMES = os.path.join(ROOT, "lab/tmp_work/sym_union_24A446.json")

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
MD.detail = False

BRANCH = ("bl", "b")


def _text(data, vm, fo, size):
    return data[fo:fo + size], vm


def collect(starts, body, vm, starts_sorted):
    """{start: [callee_starts]}, {start: {mnemonic: count}} for direct bl/b."""
    out, hists = {}, {}
    for st, en in starts:
        callees = set()
        hist = {}
        for ins in MD.disasm(body[st - vm:min(en, st + 0x4000) - vm], st):
            hist[ins.mnemonic] = hist.get(ins.mnemonic, 0) + 1
            if ins.mnemonic in BRANCH:
                try:
                    tgt = int(ins.op_str.lstrip("#"), 16)
                except ValueError:
                    continue
                i = bisect.bisect_right(starts_sorted, tgt) - 1
                if i >= 0:
                    callees.add(starts_sorted[i])
        out[st] = sorted(callees)
        hists[st] = hist
    return out, hists


def build_mac():
    data = open(MAC, "rb").read()
    vm, _vsz, fo, fsz = T.mac_segments(data)["__TEXT_EXEC"]
    names = T.mac_symbols(MAC)
    addrs = sorted(a for a in names if vm <= a < vm + fsz)
    starts = [(a, addrs[i + 1] if i + 1 < len(addrs) else vm + fsz)
              for i, a in enumerate(addrs)]
    g, h = collect(starts, data[fo:fo + fsz], vm, addrs)
    name_by_va = {a: T.norm(names[a]) for a in addrs}
    return g, h, name_by_va


def build_ios():
    funcs, _syms = M.build(IOS)
    data = open(IOS, "rb").read()
    segs = M.segments(data, M.fileset_entry(data, "com.apple.kernel"))
    vm, _v, fo, _f = next(s[1:] for s in segs if s[0] == "__TEXT_EXEC")
    starts = [(st, en) for st, en, _k, _n, _h in funcs]
    ss = [s for s, _e in starts]
    g, h = collect(starts, data[fo:fo + 0x900000], vm, ss)
    return g, h


def callers_of(graph):
    inv = {}
    for st, callees in graph.items():
        for c in callees:
            inv.setdefault(c, []).append(st)
    return inv


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--validate", type=int, default=0)
    ap.add_argument("--anchor", default=None)
    ap.add_argument("--json", default=None)
    args = ap.parse_args()

    if args.build or not os.path.exists(CACHE):
        print("building macOS call graph ...")
        mac_g, mac_h, mac_names = build_mac()
        print("macOS functions: %d" % len(mac_g))
        print("building iOS call graph ...")
        ios_g, ios_h = build_ios()
        print("iOS functions: %d" % len(ios_g))
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        with open(CACHE, "w") as f:
            json.dump({"mac": {str(k): v for k, v in mac_g.items()},
                       "mac_h": {str(k): v for k, v in mac_h.items()},
                       "mac_names": {str(k): v for k, v in mac_names.items()},
                       "ios": {str(k): v for k, v in ios_g.items()},
                       "ios_h": {str(k): v for k, v in ios_h.items()}}, f)
        print("cached %s" % CACHE)
        return 0

    blob = json.load(open(CACHE))
    mac_g = {int(k): v for k, v in blob["mac"].items()}
    mac_h = {int(k): v for k, v in blob["mac_h"].items()}
    ios_h = {int(k): v for k, v in blob["ios_h"].items()}
    mac_names = {int(k): v for k, v in blob["mac_names"].items()}
    ios_g = {int(k): v for k, v in blob["ios"].items()}
    ios_names = {int(k): v["name"] for k, v in json.load(open(NAMES))["names"].items()}
    mac_inv = callers_of(mac_g)
    ios_inv = callers_of(ios_g)
    by_name_mac = {}
    for va, nm in mac_names.items():
        by_name_mac.setdefault(nm, []).append(va)
    by_name_ios = {}
    for va, nm in ios_names.items():
        by_name_ios.setdefault(nm, []).append(va)

    def neighbours(va, graph, inv, name_map):
        callees = set(graph.get(va, []))
        callers = set(inv.get(va, []))
        return ({name_map[c] for c in callees if c in name_map},
                {name_map[c] for c in callers if c in name_map})

    def rank(name):
        """Ranked iOS candidates for a macOS function called `name`."""
        if name not in by_name_mac:
            return []
        f = by_name_mac[name][0]
        callee_names, caller_names = neighbours(f, mac_g, mac_inv, mac_names)
        want_c = {by_name_ios[n][0] for n in callee_names if n in by_name_ios}
        want_r = {by_name_ios[n][0] for n in caller_names if n in by_name_ios}
        if len(want_c) < 2:
            return []
        fh = mac_h.get(f, {})
        nf = sum(fh.values()) or 1
        scored = []
        for cand, callees in ios_g.items():
            named_c = {c for c in callees if c in ios_names}
            hit_c = len(want_c & named_c)
            if hit_c < 2:
                continue
            union_c = len(want_c | named_c) or 1
            named_r = {c for c in ios_inv.get(cand, []) if c in ios_names}
            hit_r = len(want_r & named_r)
            union_r = len(want_r | named_r) or 1
            ch = ios_h.get(cand, {})
            nc = sum(ch.values()) or 1
            dot = sum(c * ch.get(m, 0) for m, c in fh.items())
            norm = (sum(c * c for c in fh.values()) ** 0.5) * \
                   (sum(c * c for c in ch.values()) ** 0.5)
            cosine = dot / norm if norm else 0.0
            size = min(nc, nf) / float(max(nc, nf))
            score = (0.45 * hit_c / union_c
                     + 0.25 * (hit_r / union_r if want_r else 0.0)
                     + 0.20 * cosine + 0.10 * size)
            scored.append((score, cand, hit_c, len(callees)))
        scored.sort(reverse=True)
        return scored[:5]

    if args.validate:
        pool = [va for va in mac_names
                if va in mac_g and len(mac_g[va]) >= 3 and mac_names[va] in by_name_ios]
        random.seed(7)
        sample = random.sample(pool, min(args.validate, len(pool)))
        top1 = top3 = gated_n = gated_ok = 0
        for va in sample:
            name = mac_names[va]
            ranked = rank(name)
            truth = set(by_name_ios[name])
            if ranked and ranked[0][1] in truth:
                top1 += 1
            if ranked and any(c in truth for _s, c, _h, _l in ranked[:3]):
                top3 += 1
            if ranked and ranked[0][0] >= 0.80 and (
                    len(ranked) == 1 or ranked[0][0] - ranked[1][0] >= 0.10):
                gated_n += 1
                if ranked[0][1] in truth:
                    gated_ok += 1
        n = max(1, len(sample))
        print("validation: %d sampled" % len(sample))
        print("  top-1 %.0f%%   top-3 %.0f%%"
              % (100.0 * top1 / n, 100.0 * top3 / n))
        print("  gated (score>=0.80, margin>=0.10): %d cases, %.0f%% correct"
              % (gated_n, 100.0 * gated_ok / max(1, gated_n)))
        return 0

    if args.anchor:
        out = {}
        for name in args.anchor.split(","):
            ranked = rank(name.strip())
            print("%-10s %s" % (name, [(round(sc, 2), hex(c), hc, ncal)
                                       for sc, c, hc, ncal in ranked]))
            if ranked:
                out[name] = hex(ranked[0][1])
        if args.json:
            with open(args.json, "w") as f:
                json.dump(out, f, indent=1)
            print("wrote %s" % args.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
