#!/usr/bin/env python3
"""Scan one or more kext_delta_scan JSONs and report, for every candidate where
24B119 added a control-flow guard, whether a register-indexed memory *store*
(vs a load) sits in the guarded block. Those are the write-primitive shapes.

Usage:
  guard_store_scan.py [--json F ...] [--ctx 16] [--min-ratio 0.6] [--kext SUBSTR]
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
GUARD = re.compile(r"^(b\.(hi|lo|hs|ls|cs|cc|gt|ge|lt|le|eq|ne)|cbz|cbnz|tbz|tbnz|brk)\b")
# Register-indexed store: a store whose memory operand has a second component
# that is a general register (the index), e.g. `str x9,[x10,x26,lsl #3]` or
# `strb w6,[x22,w4,uxtw]`.  An immediate offset (`[x10,#0x8]`) is *not* an index.
# Store membership comes from `isa_mnem` (the single source of truth for "is
# this a memory write"): the original hand list `str|stur|stp|st1|stxr|stlxr`
# omitted the byte/halfword stores, so a register-indexed `strb`/`strh` -- the
# classic off-by-one OOB-write shape -- was invisible.  Measured on the fixed
# scan set: 9 -> 14 signatures (5 new byte/halfword indexed stores in AppleAVE2,
# AppleMesaSEPDriver and IOAudioCodecs).
IDX_OPERAND = re.compile(r"\[\s*[^,\]]+,\s*[wx]\d+\b")


def _is_store(s):
    n = s.split(" ", 1)[0]
    return isa_mnem.is_store(n, s[len(n):].strip() or None)


def is_indexed_store(s):
    """True for a memory *store* whose address uses a register index."""
    return bool(IDX_OPERAND.search(s)) and _is_store(s)

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
MD.detail = False


def kext(data, name):
    for fo, vm, nm in KF.fileset_entries(data):
        if nm == name:
            return KF.Kext(data, fo, vm, nm)
    return None


def fns(K):
    txt = None
    for seg, sect, a, sz, fo in K.sections:
        if sect == "__text":
            txt = (a, sz, fo)
            break
    if not txt:
        return []
    tva, tsz, tfo = txt
    _, _, starts = funcstarts.decode(K.data, K.name)
    starts = sorted(set(starts))
    out = []
    for i, st in enumerate(starts):
        en = starts[i + 1] if i + 1 < len(starts) else tva + tsz
        if en <= st or st < tva or en > tva + tsz:
            continue
        ins = []
        for x in disasm_all(MD, K.data[tfo + (st - tva): tfo + (en - tva)], st):
            ins.append((x.address, BIGHEX.sub("0xA", f"{x.mnemonic} {x.op_str}".strip())))
        out.append((st, ins))
    return out


def fn_map(flist):
    return {va: ins for va, ins in flist}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="append", default=None)
    ap.add_argument("--ctx", type=int, default=16)
    ap.add_argument("--min-ratio", type=float, default=0.6)
    ap.add_argument("--kext", default=None)
    args = ap.parse_args(argv)
    jsons = args.json or ["lab/kc/kext_delta_scan.json",
                          "lab/kc/kext_delta_scan_kernel.json"]

    da = open(A_PATH, "rb").read()
    db = open(B_PATH, "rb").read()

    report = []
    for jp in jsons:
        if not os.path.exists(jp):
            continue
        rep = json.load(open(jp))
        for nm, v in rep.items():
            if args.kext and args.kext not in nm:
                continue
            cands = [c for c in v["cand"] if c["added_guards"]
                     and c["ratio"] >= args.min_ratio and c["nA"] and c["nB"]
                     and 0.34 <= c["nA"] / c["nB"] <= 3.0]
            if not cands:
                continue
            ka = kext(da, nm)
            kb = kext(db, nm)
            if not ka or not kb:
                continue
            ka_f = fns(ka)
            kb_f = fns(kb)
            ma = fn_map(ka_f)
            mb = fn_map(kb_f)

            for c in cands:
                a_va = int(c["a_va"], 16)
                b_va = int(c["b_va"], 16)
                ia = ma.get(a_va)
                ib = mb.get(b_va)
                if not ia or not ib:
                    continue
                ca = [s for _, s in ia]
                cb = [s for _, s in ib]
                sm = difflib.SequenceMatcher(None, ca, cb, autojunk=False)
                guards = []
                for tag, i1, i2, j1, j2 in sm.get_opcodes():
                    if tag in ("insert", "replace"):
                        for k in range(j1, j2):
                            if GUARD.match(cb[k]):
                                guards.append(k)
                for gp in guards:
                    win = cb[gp:gp + args.ctx]
                    idx_stores = [w for w in win if is_indexed_store(w)]
                    all_stores = [w for w in win if _is_store(w)]
                    if idx_stores:
                        report.append({
                            "kext": nm, "a": c["a_va"], "b": c["b_va"],
                            "ratio": c["ratio"], "guard": cb[gp],
                            "b_addr": ib[gp][0],
                            "idx_stores": idx_stores[:4],
                            "other_stores": [s for s in all_stores if s not in idx_stores][:4],
                            "ctx": [f"{ib[k][0]:#x} {cb[k]}" for k in range(gp, gp + args.ctx)],
                        })
    report.sort(key=lambda r: (r["kext"], -r["ratio"]))
    print(f"=== {len(report)} added-guard -> register-indexed-store signatures ===")
    for r in report:
        print(f"\n[{r['kext']}] A {r['a']} -> B {r['b']}  ratio={r['ratio']}  "
              f"guard@{r['b_addr']:#x}: {r['guard']}")
        print(f"    idx_stores={r['idx_stores']}")
        if r["other_stores"]:
            print(f"    other_stores={r['other_stores']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
