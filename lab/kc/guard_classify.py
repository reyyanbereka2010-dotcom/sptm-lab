#!/usr/bin/env python3
"""For each candidate in kext_delta_scan.json, locate the newly-added unsigned
bound guard in the 24B119 function and show the memory access it protects, so we
can tell a write (str/stp) from a read (ldr/ldp).

Usage:
  guard_classify.py [--kext NAME] [--json lab/kc/kext_delta_scan.json]
                    [--min-ratio 0.6] [--max N]
"""
__import__('sys').path.append(__import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.abspath(__file__))))
from arm64_sweep import disasm_all  # noqa: E402
import argparse
import bisect
import difflib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import capstone  # noqa: E402
import isa_mnem  # noqa: E402
import kcfileset as KF  # noqa: E402
import funcstarts  # noqa: E402

A_PATH = "lab/kc/kernel-24A446.decompressed"
B_PATH = "lab/kc/kernel-24B119.decompressed"

BIGHEX = re.compile(r"0x[0-9a-fA-F]{4,}")
UB = re.compile(r"^b\.(hi|lo|hs|ls|cs|cc)\b")

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
MD.detail = False


def kext(data, name):
    for fo, vm, nm in KF.fileset_entries(data):
        if nm == name:
            return KF.Kext(data, fo, vm, nm)
    return None


def read(K, va, n):
    for seg, sect, a, s, fo in K.sections:
        if a <= va < a + s:
            o = fo + (va - a)
            return K.data[o:min(o + n, fo + s)]
    return None


def fns(K):
    """[(va, [insn_str...])] over all functions in __text."""
    txt = None
    for seg, sect, a, sz, fo in K.sections:
        if sect == "__text":
            txt = (a, sz, fo)
            break
    tva, tsz, tfo = txt
    _, _, starts = funcstarts.decode(K.data, K.name)
    starts = sorted(set(starts))
    out = []
    for i, st in enumerate(starts):
        en = starts[i + 1] if i + 1 < len(starts) else tva + tsz
        if en <= st or st < tva or en > tva + tsz:
            continue
        body = K.data[tfo + (st - tva): tfo + (en - tva)]
        ins = []
        for x in disasm_all(MD, body, st):
            op = BIGHEX.sub("0xA", x.op_str)
            ins.append((x.address, f"{x.mnemonic} {op}".strip()))
        out.append((st, ins))
    return out


def _is_store_w(w):
    """A window instruction is a memory *write* (store membership from
    `isa_mnem`, the single source of truth).  The original inline list
    `str|stur|stp|st1|stxr|stlxr` omitted the byte/halfword stores, so a guard
    gating a `strb`/`strh` -- the off-by-one write shape -- was classified as
    gating nothing.  Measured on the fixed scan set: 25 of 157 guard windows
    change."""
    n = w.split(" ", 1)[0]
    return isa_mnem.is_store(n, w[len(n):].strip() or None)


def fn_at(flist, va):
    """Function containing va, or None. flist is [(va, ins)] sorted by va."""
    vas = [x[0] for x in flist]
    i = bisect.bisect_right(vas, va) - 1
    if i < 0:
        return None
    return flist[i]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="lab/kc/kext_delta_scan.json")
    ap.add_argument("--kext", default=None)
    ap.add_argument("--min-ratio", type=float, default=0.6)
    ap.add_argument("--max", type=int, default=40)
    ap.add_argument("--ctx", type=int, default=8)
    ap.add_argument("only_stores", nargs="?", default=None)
    args = ap.parse_args(argv)

    rep = json.load(open(args.json))
    da = open(A_PATH, "rb").read()
    db = open(B_PATH, "rb").read()

    kc = {}
    for nm in (args.kext,) if args.kext else rep:
        ka = kext(da, nm)
        kb = kext(db, nm)
        if ka and kb:
            kc[nm] = (ka, kb)

    shown = 0
    for nm, (ka, kb) in kc.items():
        cands = [c for c in rep[nm]["cand"]
                 if c["added_ub"] and c["ratio"] >= args.min_ratio
                 and c["nA"] and c["nB"] and 0.34 <= c["nA"] / c["nB"] <= 3.0]
        if not cands:
            continue
        fa = fns(ka)
        fb = fns(kb)
        print(f"\n########## {nm} ({len(cands)} cands) ##########")
        for c in cands:
            if shown >= args.max:
                break
            a_va = int(c["a_va"], 16)
            b_va = int(c["b_va"], 16)
            ga = fn_at(fa, a_va)
            gb = fn_at(fb, b_va)
            if not ga or not gb:
                print(f"  {c['a_va']}->{c['b_va']}: function locate failed")
                continue
            ca = [s for _, s in ga[1]]
            cb = [s for _, s in gb[1]]
            sm = difflib.SequenceMatcher(None, ca, cb, autojunk=False)
            guard_pos = []
            for tag, i1, i2, j1, j2 in sm.get_opcodes():
                if tag in ("insert", "replace"):
                    for k in range(j1, j2):
                        if UB.match(cb[k]):
                            guard_pos.append(k)
            print(f"\n--- {nm}  A {c['a_va']} -> B {c['b_va']}  "
                  f"+ub={len(c['added_ub'])} ratio={c['ratio']} "
                  f"nA={c['nA']} nB={c['nB']} ---")
            for gp in guard_pos:
                lo = max(0, gp - args.ctx)
                hi = min(len(cb), gp + args.ctx)
                # classify: look for store/load in the guarded window after guard
                window = cb[gp:min(len(cb), gp + 12)]
                stores = [w for w in window if _is_store_w(w)]
                loads = [w for w in window if isa_mnem.is_load(w.split(" ", 1)[0])]
                print(f"    guard@B {gb[1][gp][0]:#x}: {cb[gp]}"
                      f"   stores_after={stores[:3]} loads_after={loads[:3]}")
                for k in range(lo, hi):
                    mark = ">>" if k == gp else "  "
                    print(f"      {mark} {gb[1][k][0]:#018x}  {cb[k]}")
                print()
            shown += 1
            if shown >= args.max:
                break
        if shown >= args.max:
            break
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
