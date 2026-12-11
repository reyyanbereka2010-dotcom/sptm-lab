#!/usr/bin/env python3
"""Core-kernel guard-insertion delta: target 23E254 -> 24A446 (iOS 27).

`kext_idxstore_delta.py` finds, inside a *paired, changed* kext function, an
inserted basic-block that contains a bounds guard immediately feeding a
register-indexed store -- the shape of an out-of-bounds-write fix. This driver
does the same for the core kernel and adds the *load* analogue, because the
iOS-27 advisory set includes both an OOB write (CVE-2026-28968) and OOB reads
that disclose kernel memory (CVE-2026-86903, CVE-2026-84530).

Reused from kext_idxstore_delta: build_funcs / pair_functions / scan_pair (the
signature+Jaccard pairing and the hunk alignment). Added here: an indexed-load
matcher and name attribution from the name_chain transfer.

Usage:
  core_guard_delta.py [--a KC] [--b KC] [--min-match M] [--json OUT] [--txt OUT]
"""
import argparse
import collections
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import kcfileset as KF  # noqa: E402
import funcstarts as FS  # noqa: E402
import fn_band_diff as FBD  # noqa: E402
import kext_idxstore_delta as T  # noqa: E402

CACHE = ("/private/var/folders/pk/svbtr4r914q3cry634c3p_v80000gn/T/opencode/namechain")

# Indexed LOAD with a register-controlled offset: the OOB-read shape.
IDXLOAD = re.compile(
    r"^(?:ldr|ldur|ldrh|ldrsh|ldrb|ldrsb|ldrsw|ld1|ldrsw)\s+\w+,\s*\[[xw]\d+,\s*[xw]\d+"
    r"|^ldp\s+\w+,\s*\w+,\s*\[[xw]\d+,\s*[xw]\d+")

DEFAULT_A = os.path.join(HERE, "23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5")
DEFAULT_B = os.path.join(HERE, "27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5")


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def load_names(path):
    if not os.path.exists(path):
        return {}
    return {int(k): v for k, v in json.load(open(path)).items()}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--a", default=DEFAULT_A)
    ap.add_argument("--b", default=DEFAULT_B)
    ap.add_argument("--name-a", default=os.path.join(CACHE, "names_chain.json"))
    ap.add_argument("--name-b", default=os.path.join(CACHE, "names_a446_full.json"))
    ap.add_argument("--min-match", type=float, default=0.6)
    ap.add_argument("--json", default=None)
    ap.add_argument("--txt", default=None)
    ap.add_argument("--top", type=int, default=80)
    args = ap.parse_args(argv)
    if kcimage is not None:
        kcimage.guard_pair(args.a, args.b)

    da = open(args.a, "rb").read()
    db = open(args.b, "rb").read()
    name_a = load_names(args.name_a)       # target names
    name_b = load_names(args.name_b)       # B names

    t0 = time.time()
    _n, _tb, sa = FS.decode(da, "com.apple.kernel")
    _n2, _tb2, sb = FS.decode(db, "com.apple.kernel")
    KA = T.kext_objs(da, {"com.apple.kernel"})["com.apple.kernel"]
    KB = T.kext_objs(db, {"com.apple.kernel"})["com.apple.kernel"]
    fa = T.build_funcs(da, KA, sa)
    fb = T.build_funcs(db, KB, sb)
    print("core funcs A=%d B=%d  (%.0fs)" % (len(fa), len(fb), time.time() - t0))
    pairs, new_b, free = T.pair_functions(fa, fb)
    print("pairs=%d new_b=%d free_a=%d" % (len(pairs), len(new_b), len(free)))

    hits = []
    for i, j in pairs:
        ai, bj = fa[i], fb[j]
        if ai["sig"] == bj["sig"]:
            continue                      # byte-identical histogram: unchanged
        idx, gs, hunks, mf = T.scan_pair(ai, bj)
        if mf < args.min_match:
            continue
        # inserted indexed-load hunks in B
        ins_set = set()
        for h in hunks:
            ins_set.update(h)
        load_hits = []
        for h in hunks:
            blk = bj["ins"][h[0]:h[-1] + 1]
            for x in blk:
                t = "%s %s" % (x.mnemonic, x.op_str)
                if IDXLOAD.match(t):
                    load_hits.append((x.address, t))
        if not (idx or gs or load_hits):
            continue
        hits.append({
            "a_va": ai["va"], "b_va": bj["va"],
            "a_name": name_a.get(ai["va"]), "b_name": name_b.get(bj["va"]),
            "nA": len(ai["ins"]), "nB": len(bj["ins"]), "matchfrac": round(mf, 3),
            "idx": [[a, t] for a, t in idx],
            "gs": [[g[0], g[1], g[2], g[3]] for g in gs],
            "loads": [[a, t] for a, t in load_hits],
        })

    # rank: guard->indexed access first, then indexed loads, then indexed stores
    def score(h):
        return (3 * len(h["gs"]) + 2 * len(h["loads"]) + len(h["idx"]),
                h["matchfrac"])
    hits.sort(key=score, reverse=True)

    lines = ["CORE GUARD DELTA  A=%s  B=%s" % (os.path.basename(os.path.dirname(args.a)),
                                               os.path.basename(os.path.dirname(args.b))),
             "pairs=%d hits=%d (min-match=%.2f)" % (len(pairs), len(hits), args.min_match), ""]
    for h in hits[:args.top]:
        lines.append("%-42s A %#x nA=%d -> B %#x nB=%d mf=%.2f"
                     % ((h["a_name"] or "?")[:42], h["a_va"], h["nA"],
                        h["b_va"], h["nB"], h["matchfrac"]))
        for g in h["gs"][:4]:
            lines.append("    guard->idx  B %#x: %s -> %s" % (g[0], g[1], g[2]))
        for a, t in h["loads"][:4]:
            lines.append("    +idxload    B %#x: %s" % (a, t))
        for a, t in h["idx"][:4]:
            lines.append("    +idxstore   B %#x: %s" % (a, t))
    txt = "\n".join(lines)
    print("\n" + txt)
    if args.txt:
        open(args.txt, "w").write(txt + "\n")
    if args.json:
        json.dump(hits, open(args.json, "w"))
        print("[written %s]" % args.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
