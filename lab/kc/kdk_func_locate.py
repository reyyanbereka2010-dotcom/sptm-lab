#!/usr/bin/env python3
"""Locate iOS VAs for one or more macOS-KDK functions by scoring every iOS
com.apple.kernel function against the named mac function (cosine of mnemonic
histogram * operand-shape similarity). Prints the top candidates, so a name
that the strict fuzzy pass refused (margin too small / score below cutoff) can
still be resolved with eyes open.

Usage: kdk_func_locate.py <mac.bin> <mac_syms.txt> <ios.bin> <name> [name ...]
"""
import collections
import difflib
import math
import sys

HERE = "/path/to/sptm-lab/lab/kc"
sys.path.insert(0, HERE)
sys.path.insert(0, "/path/to/sptm-lab/lab")

import mac_kernel_diff as M          # noqa: E402
import sym_transfer_macos as T       # noqa: E402


def cosine(h1, h2, n1, n2):
    if not h1 or not h2:
        return 0.0
    small, big = (h1, h2) if len(h1) <= len(h2) else (h2, h1)
    dot = sum(c * big.get(m, 0) for m, c in small.items())
    return dot / math.sqrt(n1 * n2)


def mac_target(path, syms, names_wanted):
    data = open(path, "rb").read()
    segs = T.mac_segments(data)
    vm, _vsz, fo, fsz = segs["__TEXT_EXEC"]
    names = {}
    for line in open(syms):
        p = line.split()
        if len(p) >= 3:
            try:
                names.setdefault(int(p[0], 16), p[2])
            except ValueError:
                pass
    addrs = sorted(a for a in names if vm <= a < vm + fsz)
    out = []
    for i, a in enumerate(addrs):
        nm = names[a]
        if not any(w == nm for w in names_wanted):
            continue
        end = addrs[i + 1] if i + 1 < len(addrs) else vm + fsz
        if end - a > 0x8000:
            continue
        code = data[fo + (a - vm):fo + (end - vm)]
        key, n, hist = M.mnem_hist(code, a)
        out.append({"name": nm, "va": a, "n": n, "hist": hist,
                    "shape": T.shape(code, a)})
    return out


def main():
    macbin, syms, iosbin = sys.argv[1:4]
    want = sys.argv[4:]
    targets = mac_target(macbin, syms, want)
    for t in targets:
        print(f"target {t['name']} mac={t['va']:#x} insns={t['n']}")

    ios = open(iosbin, "rb").read()
    segs = M.segments(ios, M.fileset_entry(ios, "com.apple.kernel"))
    i_vm, _v, i_fo, _f = next(s[1:] for s in segs if s[0] == "__TEXT_EXEC")
    funcs, _ = M.build(iosbin)

    for t in targets:
        hits = []
        for st, en, _key, n, hist in funcs:
            if n < 4:
                continue
            ratio = n / float(t["n"])
            if not (0.6 <= ratio <= 1.6):
                continue
            cos = cosine(hist, t["hist"], n, t["n"])
            if cos < 0.85:
                continue
            body = ios[i_fo + (st - i_vm):i_fo + (en - i_vm)]
            sim = difflib.SequenceMatcher(
                None, T.shape(body, st), t["shape"]).quick_ratio()
            hits.append((cos * sim, st, en, n, cos, sim))
        hits.sort(reverse=True)
        print(f"=== {t['name']} top candidates:")
        for score, st, en, n, cos, sim in hits[:6]:
            print(f"   {st:#x}-{en:#x} insns={n} score={score:.3f} cos={cos:.3f} sim={sim:.3f}")


if __name__ == "__main__":
    main()
