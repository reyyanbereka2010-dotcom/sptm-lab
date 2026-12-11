#!/usr/bin/env python3
"""Branch-direction bound scan: aligned function pairs whose instruction COUNT is
near-equal and whose ONLY mnemonic changes are conditional branches (or
compare-family mnemonics). Catches `b.hs <-> b.lo`, `b.hi <-> b.ls`,
`b.ge <-> b.le`, i.e. an off-by-one bound tightened without adding an
instruction or changing an immediate."""
import importlib.util
import os
import sys
from difflib import SequenceMatcher

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.dirname(_HERE))
import capstone
from kext_semdiff import load_kext, bodies, align, loose  # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
COND = {"b.eq", "b.ne", "b.hs", "b.lo", "b.hi", "b.ls", "b.ge", "b.le",
        "b.gt", "b.lt", "b.mi", "b.pl", "b.vs", "b.vc"}
CMPS = {"cmp", "cmn", "ccmp", "ccmn", "tst", "subs", "adds"}


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def mn(body, base):
    return [i.mnemonic for i in MD.disasm(body, base)]


def scan(po, pn, name, max_net=4):
    vo, to, oo = load_kext(po, name)
    vn, tn, on = load_kext(pn, name)
    bo, bn = bodies(to, oo), bodies(tn, on)
    out = []
    for kind, i, j in align(bo, bn, loose):
        if kind != "pair":
            continue
        lo = loose(bo[i][1], vo + bo[i][0])
        ln = loose(bn[j][1], vn + bn[j][0])
        if lo == ln:
            continue
        if abs(len(lo) - len(ln)) > max_net:
            continue
        mo = mn(bo[i][1], vo + bo[i][0])
        mn_ = mn(bn[j][1], vn + bn[j][0])
        sm = SequenceMatcher(a=mo, b=mn_, autojunk=False)
        changed = []
        for op, i1, i2, j1, j2 in sm.get_opcodes():
            if op == "equal":
                continue
            for k in range(max(i2 - i1, j2 - j1)):
                a = mo[i1 + k] if i1 + k < i2 else None
                b = mn_[j1 + k] if j1 + k < j2 else None
                changed.append((a, b))
        if not changed:
            continue
        only_branch = all(
            (a in COND or b in COND or a in CMPS or b in CMPS)
            for a, b in changed)
        if only_branch and any(a in COND or b in COND for a, b in changed):
            out.append((vo + bo[i][0], vn + bn[j][0],
                        len(lo), len(ln), changed))
    return out


def main(argv):
    po, pn = argv[0], argv[1]
    if kcimage is not None:
        kcimage.guard_pair(po, pn)
    names = argv[2:]
    for name in names:
        try:
            rows = scan(po, pn, name)
        except SystemExit:
            continue
        if rows:
            print(f"== {name} ==")
            for va, vn, no, nn, ch in rows:
                print(f"  {va:#x} -> {vn:#x} ins {no}->{nn} changes={ch}")


if __name__ == "__main__":
    main(sys.argv[1:])
