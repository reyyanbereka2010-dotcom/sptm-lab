#!/usr/bin/env python3
"""
[INPUT]: two kernelcaches and a kext name. Reuses kext_regions
         (lab/kext_callers) for the section VA table, decode
         (lab/kc/funcstarts) for exact function bounds, capstone for decode.
[OUTPUT]: every function whose sequence of NON-ADDRESS immediates changed, i.e.
          the summary of (mnemonic, imm) pairs for immediates that do NOT land
          inside any mapped section VA range. Address operands (branch targets,
          adrp-fed pointers, load/store displacements into mapped sections) are
          dropped, so a pure layout shift produces nothing, while a changed
          bounds constant (`cmp w8, #6` -> `cmp w8, #7`) is reported.
[POS]: kext_semdiff folds every immediate to #N, which hides a constant-only
       fix; canon_insns keeps the offset inside a section, which shifts with
       layout. This tool folds address operands completely, so it is the only
       one of the three that is both relocation-invariant and constant-exact.

Usage:
  avd112689_constdiff.py <old_kc> <new_kc> <kext> [--show N] [--max-print N]
"""
import difflib
import os
import sys

import capstone

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.dirname(_HERE))

from kext_callers import kext_regions                 # noqa: E402
from funcstarts import decode as decode_starts        # noqa: E402
from arm64_sweep import disasm_all                    # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True
BTI_C = 0xD503245F


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def load(path, name):
    data = open(path, "rb").read()
    regs = kext_regions(data)
    va = text = None
    for f0, f1, base, kn, sn in regs:
        if kn == name and sn == "__text":
            va, text = base, data[f0:f1]
            break
    if text is None:
        raise SystemExit(f"{name}: no __text")
    try:
        _nm, _b, s = decode_starts(data, name)
        starts = sorted({x - va for x in s if va <= x < va + len(text)})
    except SystemExit:
        starts = [i for i in range(0, len(text) - 3, 4)
                  if int.from_bytes(text[i:i + 4], "little") == BTI_C]
    if starts and starts[0] != 0:
        starts.insert(0, 0)
    funcs = []
    for k, i in enumerate(starts):
        end = starts[k + 1] if k + 1 < len(starts) else len(text)
        if end > i:
            funcs.append((va + i, text[i:end]))
    return va, text, regs, funcs


def in_region(regs, v):
    # capstone reports a PC-relative target as a SIGNED 64-bit immediate, so a
    # kernel VA like 0xfffffff008659160 arrives negative; mask before comparing.
    v &= 0xFFFFFFFFFFFFFFFF
    for f0, f1, base, kn, sn in regs:
        if base <= v < base + (f1 - f0):
            return True
    return False


BOUND_OPS = {
    "cmp", "cmn", "tst", "ccmp", "ccmn", "csel", "csinc", "csinv", "csneg",
    "cset", "csetm", "cinc", "cneg", "and", "ands", "orr", "eor",
    "mov", "movz", "movn", "movk", "ubfiz", "ubfx", "sbfx", "bfi", "bfxil",
    "lsl", "lsr", "asr", "mul", "umull", "smull", "smulh", "umulh",
}


def summary(body, base, regs):
    """(mnemonics, consts) where consts keeps only non-address immediates on
    instructions that can carry a bounds constant."""
    mnem = []
    consts = []
    for x in disasm_all(MD, body, base):
        mnem.append(x.mnemonic)
        if x.mnemonic not in BOUND_OPS:
            continue
        for o in x.operands:
            if o.type == capstone.arm64.ARM64_OP_IMM and not in_region(regs, o.imm):
                consts.append(f"{x.mnemonic}:{o.imm:#x}")
    return tuple(mnem), tuple(consts)


def main(argv):
    po, pn, name = argv[0], argv[1], argv[2]
    if kcimage is not None:
        kcimage.guard_pair(po, pn)
    show = int(argv[argv.index("--show") + 1]) if "--show" in argv else 3
    maxp = int(argv[argv.index("--max-print") + 1]) if "--max-print" in argv else 60
    vo, to, ro, fo = load(po, name)
    vn, tn, rn, fn = load(pn, name)
    print(f"{name}: funcs {len(fo)} -> {len(fn)}  "
          f"__text {len(to):#x} -> {len(tn):#x} ({len(tn)-len(to):+#x})")
    so = [summary(b, va, ro) for va, b in fo]
    sn = [summary(b, va, rn) for va, b in fn]
    sm = difflib.SequenceMatcher(a=[s[0] for s in so],
                                 b=[s[0] for s in sn], autojunk=False)
    shown = ndiff = 0
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            for d in range(i2 - i1):
                i, j = i1 + d, j1 + d
                if so[i][1] == sn[j][1]:
                    continue
                ndiff += 1
                if shown >= maxp:
                    continue
                shown += 1
                print(f"\n=== [{ndiff}] {fo[i][0]:#x} -> {fn[j][0]:#x}  "
                      f"({len(so[i][1])} consts -> {len(sn[j][1])})")
                if shown <= show:
                    s2 = difflib.SequenceMatcher(a=so[i][1], b=sn[j][1],
                                                 autojunk=False)
                    for o2, a1, a2, b1, b2 in s2.get_opcodes():
                        if o2 == "equal":
                            continue
                        tag = {"replace": "~", "delete": "-",
                               "insert": "+"}[o2]
                        print(f"  [{tag}] O {a1}:{a2}  N {b1}:{b2}")
                        for k in range(a1, a2):
                            print(f"     O {k:4d} {so[i][1][k]}")
                        for k in range(b1, b2):
                            print(f"     N {k:4d} {sn[j][1][k]}")
        elif op == "replace":
            n = max(i2 - i1, j2 - j1)
            for d in range(n):
                i = i1 + d if i1 + d < i2 else None
                j = j1 + d if j1 + d < j2 else None
                if i is None or j is None:
                    continue
                if so[i][1] != sn[j][1]:
                    ndiff += 1
        else:
            print(f"\n!!! structural {op} old#{i1}:{i2} new#{j1}:{j2}")
    print(f"\nconstant-different functions: {ndiff} (printed {shown})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
