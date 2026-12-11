#!/usr/bin/env python3
"""
[INPUT]: depends on load_kext()/bodies()/align()/loose()/MD from
         lab/kc/kext_semdiff.py and the sweep JSONs written by
         lab/kc/bounddelta_sweep.py for the five builds newer than 23E254.
[OUTPUT]: for every swept function that gained a real insert run, the earliest
          newer build it appears in plus the literal instruction text of that
          insert run (real immediates, branch targets), so a guard can be read
          without loading the kernelcache by hand.
[POS]: the evidence producer for results/app_openable_bound_delta_sweep_2026-12-01.md;
       bounddelta_reduce.py ranks, this renders the bytes behind each rank.

Usage: bounddelta_evidence.py [min_net] [kext_filter]
"""
import json
import os
import sys
from difflib import SequenceMatcher

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

from kext_semdiff import MD, align, bodies, load_kext, loose  # noqa: E402

KC = {
    "23E254": "lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5",
    "23F77": "lab/kc/26.5/23F77__iPhone17,5/kernelcache.release.iPhone17,5",
    "23G71": "lab/kc/26.6/23G71__iPhone17,5/kernelcache.release.iPhone17,5",
    "23G83": "lab/kc/26.6.1/23G83__iPhone17,5/kernelcache.release.v59",
    "24A446": "lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5",
    "24B156": "lab/kc/27.2.1/24B156__iPhone17,5/kernelcache.release.iPhone17,5",
}
NEW = ["23F77", "23G71", "23G83", "24A446", "24B156"]
VER = {"23F77": "26.5", "23G71": "26.6", "23G83": "26.6.1",
       "24A446": "27.0.1", "24B156": "27.2.1"}


def raw(body, base):
    return [f"{x.mnemonic} {x.op_str}" for x in MD.disasm(body, base)]


def ins_runs(lo, ln):
    sm = SequenceMatcher(a=lo, b=ln, autojunk=False)
    return [op for op in sm.get_opcodes() if op[0] != "equal"]


def main(argv):
    min_net = int(argv[0]) if argv else 4
    only = argv[1] if len(argv) > 1 else None
    jj = {t: json.load(open(f"/tmp/bd_{t}.json")) for t in NEW}

    # kext -> va_old -> (first_tag, net, verdict, n_old, n_new)
    cand = {}
    for k in jj["23F77"]["kexts"]:
        if only and only not in k:
            continue
        seen = {}
        for t in NEW:
            e = jj[t]["kexts"].get(k) or {}
            for r in e.get("kept", []):
                if r["kind"] != "pair" or r["va_old"] is None:
                    continue
                net = len(r["inserts"]) - len(r["deletes"])
                if net < min_net:
                    continue
                p = seen.get(r["va_old"])
                if p is None or net > p[1]:
                    seen[r["va_old"]] = (t, net, r["verdict"], r["n_old"], r["n_new"])
        if seen:
            cand[k] = seen

    for k in sorted(cand):
        head = f"########## {k} ##########"
        print(head)
        for va, (tag, net, verdict, no, nn) in sorted(cand[k].items()):
            vo, to, oo = load_kext(KC["23E254"], k)
            vn, tn, on = load_kext(KC[tag], k)
            bo, bn = bodies(to, oo), bodies(tn, on)
            hit = None
            for kind, i, j in align(bo, bn, loose):
                if kind == "pair" and vo + bo[i][0] == va:
                    hit = (i, j)
                    break
            print(f"\n--- {k} {va:#x}  first={tag}({VER[tag]}) net={net:+d} "
                  f"{verdict} ins {no}->{nn}")
            if not hit:
                print("    (no aligned pair found on re-read)")
                continue
            i, j = hit
            lo = loose(bo[i][1], vo + bo[i][0])
            ln = loose(bn[j][1], vn + bn[j][0])
            so = raw(bo[i][1], vo + bo[i][0])
            sn = raw(bn[j][1], vn + bn[j][0])
            sm = SequenceMatcher(a=lo, b=ln, autojunk=False)
            for op, i1, i2, j1, j2 in sm.get_opcodes():
                if op == "equal":
                    continue
                if op in ("insert", "replace"):
                    for x in sn[j1:j2]:
                        print(f"    + {x}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
