#!/usr/bin/env python3
"""copy_anchor.py — find copyout on 24A446 without symbols, by export reach.

`copyout`/`copyin` are exported so that kexts can bind them. That gives a filter
no body-shape method has: a candidate address must be *imported by many kexts*
(it is in their `__auth_got`/`__got` slots). Combine that with the macOS
histogram profile of the same function and rank.

This produces **candidates**, not an anchor: a histogram cosine alone is known to
be non-discriminative here (a function whose shape similarity to macOS `copyout`
was 0.054 still scored cosine 0.975). A candidate becomes an anchor only after an
instruction-level read.

    ~/pwnenv/bin/python lab/kc/copy_anchor.py [--top 12] [--json OUT]
"""
import argparse
import collections
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

import capstone  # noqa: E402
import indirect_calls as IC  # noqa: E402
import mac_kernel_diff as M  # noqa: E402
import sym_transfer_macos as T  # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
MD.detail = False


def mac_profile(path, name):
    data = open(path, "rb").read()
    vm, _v, fo, fsz = T.mac_segments(data)["__TEXT_EXEC"]
    syms = T.mac_symbols(path)
    addrs = sorted(a for a in syms if vm <= a < vm + fsz)
    for i, a in enumerate(addrs):
        if syms[a] == name:
            end = addrs[i + 1] if i + 1 < len(addrs) else vm + fsz
            code = data[fo + (a - vm):fo + (end - vm)]
            _k, n, hist = M.mnem_hist(code, a)
            return n, hist
    return None


def cosine(h1, h2):
    n1 = math.sqrt(sum(c * c for c in h1.values()))
    n2 = math.sqrt(sum(c * c for c in h2.values()))
    return sum(c * h2.get(m, 0) for m, c in h1.items()) / (n1 * n2) if n1 and n2 else 0.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=12)
    ap.add_argument("--json", default=None)
    args = ap.parse_args()

    img = IC.Image()
    importers = collections.defaultdict(set)
    for name, _h in img.fs:
        try:
            slots = img.slots(name)
        except Exception:
            continue
        for _slot, tgt in slots.items():
            importers[tgt].add(name)

    prof = mac_profile("/System/Library/Kernels/kernel.release.t8142", "_copyout")
    if not prof:
        raise SystemExit("macOS _copyout not found")
    n_mac, hist_mac = prof
    print("macOS _copyout: %d insns" % n_mac)
    print("kexts decoded: %d, distinct imported targets: %d"
          % (len(img.fs), len(importers)))

    rows = []
    for tgt, imps in importers.items():
        if len(imps) < 3:
            continue
        body = img.read_kext("com.apple.kernel", tgt, 0x2000)
        insns = list(MD.disasm(body, tgt))
        if not insns:
            continue
        hist = collections.Counter(i.mnemonic for i in insns)
        rows.append((len(imps), tgt, len(insns), cosine(hist_mac, dict(hist))))
    rows.sort(reverse=True)

    print("\n%-14s %-8s %-6s %s" % ("importers", "target", "insns", "cosine"))
    for n_imp, tgt, n_ins, cos in rows[:args.top]:
        print("%-14d 0x%x %-6d %.3f" % (n_imp, tgt, n_ins, cos))

    if args.json:
        os.makedirs(os.path.dirname(args.json), exist_ok=True)
        with open(args.json, "w") as f:
            json.dump({"mac_copyout_insns": n_mac,
                       "rows": [{"importers": n, "va": hex(t), "insns": i, "cosine": round(c, 3)}
                                for n, t, i, c in rows[:args.top * 4]]}, f, indent=1)
        print("\nwrote %s" % args.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
