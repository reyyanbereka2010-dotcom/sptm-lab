#!/usr/bin/env python3
"""
[INPUT]: depends on load_kext()/bodies()/align()/loose() from lab/kc/kext_semdiff.py.
[OUTPUT]: for one (old_kernel, new_kernel, kext) triple, prints every function
          whose loose (immediate-folded) instruction SEQUENCE changed, plus, for
          each inserted/added run, a classifier verdict: does the new code add a
          compare+branch bound, an overflow-checked multiply, a trap (brk), or
          only a relocation/logging call?
[POS]: driver for the app-openable bound-delta sweep. kext_semdiff.py prints the
       raw delta; this tool turns it into kept-candidate rows so the sweep over
       many kexts and many builds stays scriptable and comparable.

Usage:
  bounddelta_sweep.py <old_kc> <new_kc> <kext> [<kext> ...] [--json PATH]
                      [--max-fn N]
"""
import json
import os
import re
import sys
from difflib import SequenceMatcher

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.dirname(_HERE))

from kext_semdiff import align, bodies, load_kext, loose  # noqa: E402

# instructions that indicate a bounds / overflow / trap guard
CMPOPS = ("cmp", "cmn", "tst", "ccmp", "ccmn", "subs", "adds", "ands", "bics")
BRANCHES = ("b.", "cbz", "cbnz", "tbz", "tbnz")
MULS = ("umull", "smull", "mul", "madd", "msub", "umaddl", "umulh", "smulh")


def mnem(ins):
    return ins.split()[0] if ins else ""


def classify(newruns):
    """Return (verdict, evidence) for the set of inserted/replaced NEW opcodes."""
    has_cmp = any(m in CMPOPS for m in map(mnem, newruns))
    has_br = any(any(m.startswith(b) for b in BRANCHES) for m in map(mnem, newruns))
    has_trap = any(mnem(i) == "brk" for i in newruns)
    has_mul = any(m in MULS for m in map(mnem, newruns))
    # a compare/branch pair interleaved with an index/length load
    has_load = any(mnem(i).startswith(("ldr", "ldrb", "ldrh", "ldp", "ldur"))
                   for i in newruns)
    if has_trap:
        return "TRAP", "brk inserted"
    if has_cmp and has_br:
        if has_mul:
            return "BOUND+MUL", "cmp/branch + multiply"
        return "BOUND", "cmp/branch pair"
    if has_mul and (has_cmp or has_br):
        return "OVF", "multiply + test/branch"
    if has_cmp:
        return "CMP-ONLY", "compare without a branch in the run"
    if has_br and has_load:
        return "BRANCH-ONLY", "branch on a load, no explicit compare"
    return "OTHER", "no compare/branch/trap in the inserted run"


def run_pair(po, pn, name, max_fn):
    vo, to, oo = load_kext(po, name)
    vn, tn, on = load_kext(pn, name)
    bo, bn = bodies(to, oo), bodies(tn, on)
    rows = []
    for kind, i, j in align(bo, bn, loose):
        if kind == "del":
            rows.append({"kind": "del", "va_old": vo + bo[i][0],
                         "va_new": None, "inserts": [], "deletes": [],
                         "n_old": None, "n_new": None})
            continue
        if kind == "ins":
            lo = loose(bn[j][1], vn + bn[j][0])
            rows.append({"kind": "ins", "va_old": None, "va_new": vn + bn[j][0],
                         "n_new": len(lo),
                         "inserts": lo[:120], "deletes": [],
                         "n_old": None})
            continue
        lo = loose(bo[i][1], vo + bo[i][0])
        ln = loose(bn[j][1], vn + bn[j][0])
        if lo == ln:
            continue
        sm = SequenceMatcher(a=lo, b=ln, autojunk=False)
        ins, dele = [], []
        for op, i1, i2, j1, j2 in sm.get_opcodes():
            if op in ("insert", "replace"):
                ins += ln[j1:j2]
            if op in ("delete", "replace"):
                dele += lo[i1:i2]
        rows.append({"kind": "pair", "va_old": vo + bo[i][0],
                     "va_new": vn + bn[j][0], "n_old": len(lo), "n_new": len(ln),
                     "inserts": ins, "deletes": dele})
    # keep only functions with a non-empty inserted run on the new side
    kept = [r for r in rows if r["inserts"]]
    return rows, kept


def main(argv):
    if len(argv) < 3:
        raise SystemExit(__doc__)
    po, pn = argv[0], argv[1]
    max_fn = 40
    jpath = None
    rest = argv[2:]
    if "--max-fn" in rest:
        k = rest.index("--max-fn")
        max_fn = int(rest[k + 1])
        del rest[k:k + 2]
    if "--json" in rest:
        k = rest.index("--json")
        jpath = rest[k + 1]
        del rest[k:k + 2]
    kexts = [a for a in rest if not a.startswith("--")]
    out = {"old": po, "new": pn, "kexts": {}}
    for name in kexts:
        try:
            rows, kept = run_pair(po, pn, name, max_fn)
        except SystemExit as exc:
            print(f"### {name}: NOT-FOUND ({exc})")
            out["kexts"][name] = {"error": str(exc)}
            continue
        print(f"### {name}: kept {len(kept)} / changed {len([r for r in rows if r['kind']!='pair' or r['inserts'] or r['deletes']])}")
        rec = []
        for r in kept[:max_fn]:
            verdict, ev = classify(r["inserts"])
            va = r["va_old"] if r["va_old"] is not None else r["va_new"]
            print(f"  [{r['kind']}] {va:#x} "
                  f"ins {r.get('n_old')}->{r.get('n_new')} "
                  f"inserts={len(r['inserts'])} deletes={len(r['deletes'])} "
                  f"=> {verdict} ({ev})")
            rec.append({"kind": r["kind"], "va_old": r["va_old"],
                        "va_new": r["va_new"], "n_old": r["n_old"],
                        "n_new": r["n_new"], "verdict": verdict,
                        "evidence": ev, "inserts": r["inserts"],
                        "deletes": r["deletes"]})
        out["kexts"][name] = {"kept": rec, "n_rows": len(rows)}
    if jpath:
        with open(jpath, "w") as fh:
            json.dump(out, fh, indent=1)
        print(f"# wrote {jpath}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
