#!/usr/bin/env python3
"""
[INPUT]: depends on the JSON files written by lab/kc/bounddelta_sweep.py.
[OUTPUT]: prints, for a given kext and target build, the insert/delete runs of
          every kept function, so a candidate guard can be read directly.
[POS]: reading aid for the bound-delta sweep; it turns the sweep JSON into the
       per-function delta needed to confirm or reject a bound candidate.
"""
import json
import sys


def show(tag, kext, only_va=None, min_net=2):
    j = json.load(open(f"/tmp/bd_{tag}.json"))
    k = j["kexts"].get(kext)
    if not k or "kept" not in k:
        print(f"[{tag}] {kext}: none")
        return
    for r in k["kept"]:
        va = r["va_old"] if r["va_old"] is not None else r["va_new"]
        if only_va and va != only_va:
            continue
        net = len(r["inserts"]) - len(r["deletes"])
        if r["kind"] == "pair" and net < min_net:
            continue
        print(f"[{tag}] {kext} {r['kind']} {va:#x} "
              f"ins {r.get('n_old')}->{r.get('n_new')} "
              f"net={net:+d} verdict={r['verdict']}")
        for x in r["inserts"]:
            print(f"    +N {x}")
        for x in r["deletes"]:
            print(f"    -O {x}")


if __name__ == "__main__":
    tag = sys.argv[1]
    kext = sys.argv[2]
    va = int(sys.argv[3], 16) if len(sys.argv) > 3 else None
    mn = int(sys.argv[4]) if len(sys.argv) > 4 else 2
    show(tag, kext, va, min_net=mn)
