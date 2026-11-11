#!/usr/bin/env python3
"""Find candidates where 24B119 added a bounds check whose bound is loaded from
memory -- `cmp wX, [xY+off]`, `subs`, `ccmp ... , [..]` -- paired with an added
conditional branch. That is the ANE-fix shape (`cmp w19, [x22+0x48]; b.hs`).

Usage:
  memcmp_guards.py [--json F ...] [--min-ratio 0.5] [--kext SUBSTR] [--limit N]
"""
__import__('sys').path.append(__import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.abspath(__file__))))
from arm64_sweep import disasm_all  # noqa: E402
import argparse
import difflib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import capstone  # noqa: E402
import kcfileset as KF  # noqa: E402
import funcstarts  # noqa: E402

A_PATH = "lab/kc/kernel-24A446.decompressed"
B_PATH = "lab/kc/kernel-24B119.decompressed"
BIGHEX = re.compile(r"0x[0-9a-fA-F]{4,}")
BR = re.compile(r"^b\.(hi|lo|hs|ls|cs|cc|gt|ge|lt|le|eq|ne)\b|^cbnz|^cbz|^tbz|^tbnz")
MEMOP = re.compile(r"\bcmp\b.*\[|^subs\b.*\[|^ccmp\b.*\[")
MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)


def kext(data, name):
    for fo, vm, nm in KF.fileset_entries(data):
        if nm == name:
            return KF.Kext(data, fo, vm, nm)
    return None


def funcs(K):
    txt = None
    for seg, sect, a, sz, fo in K.sections:
        if sect == "__text":
            txt = (a, sz, fo)
            break
    if not txt:
        return {}
    tva, tsz, tfo = txt
    _, _, starts = funcstarts.decode(K.data, K.name)
    starts = sorted(set(starts))
    out = {}
    for i, st in enumerate(starts):
        en = starts[i + 1] if i + 1 < len(starts) else tva + tsz
        if en <= st or st < tva or en > tva + tsz:
            continue
        ins = []
        for x in disasm_all(MD, K.data[tfo + (st - tva): tfo + (en - tva)], st):
            ins.append(BIGHEX.sub("0xA", f"{x.mnemonic} {x.op_str}".strip()))
        out[st] = ins
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="append", default=None)
    ap.add_argument("--min-ratio", type=float, default=0.5)
    ap.add_argument("--kext", default=None)
    ap.add_argument("--limit", type=int, default=200)
    args = ap.parse_args(argv)
    jsons = args.json or ["lab/kc/kext_delta_scan.json",
                          "lab/kc/kext_delta_scan_kernel.json"]
    da = open(A_PATH, "rb").read()
    db = open(B_PATH, "rb").read()
    cache = {}
    shown = 0
    for jp in jsons:
        if not os.path.exists(jp):
            continue
        rep = json.load(open(jp))
        for nm, v in rep.items():
            if args.kext and args.kext not in nm:
                continue
            cands = [c for c in v["cand"] if c["ratio"] >= args.min_ratio
                     and c["nA"] and c["nB"] and 0.4 <= c["nA"] / c["nB"] <= 2.5]
            if not cands:
                continue
            if nm not in cache:
                cache[nm] = (funcs(kext(da, nm)), funcs(kext(db, nm)))
            fa, fb = cache[nm]
            for c in cands:
                ia = fa.get(int(c["a_va"], 16))
                ib = fb.get(int(c["b_va"], 16))
                if not ia or not ib:
                    continue
                sm = difflib.SequenceMatcher(None, ia, ib, autojunk=False)
                added = []
                for tag, i1, i2, j1, j2 in sm.get_opcodes():
                    if tag in ("insert", "replace"):
                        added += ib[j1:j2]
                memcmp = [s for s in added if MEMOP.search(s)]
                brs = [s for s in added if BR.match(s)]
                if memcmp and brs:
                    print(f"\n##### [{nm}] A {c['a_va']} -> B {c['b_va']} "
                          f"ratio={c['ratio']} nA={c['nA']} nB={c['nB']}")
                    print(f"   memcmp+: {memcmp}")
                    print(f"   branch+: {brs}")
                    shown += 1
                    if shown >= args.limit:
                        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
