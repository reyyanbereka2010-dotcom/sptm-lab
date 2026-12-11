#!/usr/bin/env python3
"""
[INPUT]: depends on load_kext()/bodies()/align()/loose()/strict() from
         lab/kc/kext_semdiff.py.
[OUTPUT]: for one function identified by its 23E254 VA, prints the changed
          blocks of the loose sequence diff with the REAL (non-folded) strict
          text on both sides, so a guard's immediates and branch targets are
          visible.
[POS]: confirmation tool for a bound-delta candidate; kext_semdiff.py prints the
       folded shape, this prints the literal instructions a reader needs to
       judge a guard.

Usage: bounddelta_show.py <old_kc> <new_kc> <kext> <va_old_hex> [ctx]
"""
import os
import sys
from difflib import SequenceMatcher

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kext_semdiff import MD, align, bodies, load_kext, loose  # noqa: E402


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def raw(body, base):
    """Unfolded disassembly text (real immediates and displacements)."""
    return [f"{x.mnemonic} {x.op_str}" for x in MD.disasm(body, base)]


def main(argv):
    po, pn, name, va = argv[0], argv[1], argv[2], int(argv[3], 16)
    if kcimage is not None:
        kcimage.guard_pair(po, pn)
    ctx = int(argv[4]) if len(argv) > 4 else 6
    vo, to, oo = load_kext(po, name)
    vn, tn, on = load_kext(pn, name)
    bo, bn = bodies(to, oo), bodies(tn, on)
    for kind, i, j in align(bo, bn, loose):
        if kind != "pair":
            continue
        if vo + bo[i][0] != va:
            continue
        lo = loose(bo[i][1], vo + bo[i][0])
        ln = loose(bn[j][1], vn + bn[j][0])
        so = raw(bo[i][1], vo + bo[i][0])
        sn = raw(bn[j][1], vn + bn[j][0])
        print(f"{name} {va:#x} -> {vn + bn[j][0]:#x}  "
              f"len {len(lo)} -> {len(ln)}")
        sm = SequenceMatcher(a=lo, b=ln, autojunk=False)
        for op, i1, i2, j1, j2 in sm.get_opcodes():
            if op == "equal":
                continue
            print(f"  [{op}] old#{i1}:{i2} new#{j1}:{j2}")
            for k in range(max(0, i1 - ctx), min(len(so), i2 + ctx)):
                m = "> " if i1 <= k < i2 else "  "
                print(f"   O{m}{k:5d} {so[k]}")
            for k in range(max(0, j1 - ctx), min(len(sn), j2 + ctx)):
                m = "> " if j1 <= k < j2 else "  "
                print(f"   N{m}{k:5d} {sn[k]}")
        return 0
    print(f"{name}: no paired function at {va:#x}")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
