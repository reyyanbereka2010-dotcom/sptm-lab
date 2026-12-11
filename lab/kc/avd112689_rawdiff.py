#!/usr/bin/env python3
"""
[INPUT]: two kernelcaches and a kext name. Reuses kext_sections/get_section/
         canon_insns (lab/kc/kext_func_diff) and decode (lab/kc/funcstarts).
[OUTPUT]: every function whose canonical instruction list differs between the
          two builds, where the canonical form folds only ABSOLUTE ADDRESSES
          (branch targets, adrp-fed pointers) and PRESERVES every other
          immediate and memory displacement.
[POS]: kext_semdiff.py's loose/strict normalisations both fold #imm to #N, so a
       fix that changes only a comparison constant (`cmp w8, #6` -> `#7`) is
       invisible to it. This tool is the constant-sensitive complement: it is
       what proves or disproves a "bounds-check constant changed" hypothesis.

Alignment is by the mnemonic-only sequence, so a reordering or a structural
edit still pairs the right functions; then canonical instructions decide whether
the pair really differs.

Usage:
  avd112689_rawdiff.py <old_kc> <new_kc> <kext> [--show N] [--max-print N]
"""
import difflib
import os
import sys

import capstone

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.dirname(_HERE))

from kext_func_diff import get_section, kext_sections, canon_insns  # noqa: E402
from funcstarts import decode as decode_starts                       # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True
BTI_C = 0xD503245F


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def load(path, name):
    data = open(path, "rb").read()
    _n, secs, rng = kext_sections(data, name)
    va, text = get_section(data, secs, "__TEXT_EXEC", "__text")
    if not text:
        va, text = get_section(data, secs, "__TEXT", "__text")
    try:
        _nm, _base, s = decode_starts(data, name)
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
    return va, text, secs, rng, funcs


def mnemonics(body, base):
    return tuple(x.mnemonic for x in MD.disasm(body, base))


def main(argv):
    po, pn, name = argv[0], argv[1], argv[2]
    if kcimage is not None:
        kcimage.guard_pair(po, pn)
    show = int(argv[argv.index("--show") + 1]) if "--show" in argv else 2
    maxp = int(argv[argv.index("--max-print") + 1]) if "--max-print" in argv else 40
    vo, to, so, ro, fo = load(po, name)
    vn, tn, sn, rn, fn = load(pn, name)
    print(f"{name}: funcs {len(fo)} -> {len(fn)}  "
          f"__text {len(to):#x} -> {len(tn):#x} ({len(tn)-len(to):+#x})")
    ko = [mnemonics(b, va) for va, b in fo]
    kn = [mnemonics(b, va) for va, b in fn]
    sm = difflib.SequenceMatcher(a=ko, b=kn, autojunk=False)
    shown = 0
    ndiff = 0
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            for d in range(i2 - i1):
                i, j = i1 + d, j1 + d
                co = canon_insns(fo[i][1], fo[i][0], so)
                cn = canon_insns(fn[j][1], fn[j][0], sn)
                if co == cn:
                    continue
                ndiff += 1
                if shown >= maxp:
                    continue
                shown += 1
                print(f"\n=== [{ndiff}] {fo[i][0]:#x} -> {fn[j][0]:#x} "
                      f"  ins {len(co)} -> {len(cn)} ({len(cn)-len(co):+d})")
                if shown <= show:
                    sm2 = difflib.SequenceMatcher(a=co, b=cn, autojunk=False)
                    for o2, a1, a2, b1, b2 in sm2.get_opcodes():
                        if o2 == "equal":
                            continue
                        tag = {"replace": "~", "delete": "-",
                               "insert": "+"}[o2]
                        print(f"  [{tag}] O {a1}:{a2}  N {b1}:{b2}")
                        for k in range(a1, a2):
                            print(f"     O {k:4d} {co[k]}")
                        for k in range(b1, b2):
                            print(f"     N {k:4d} {cn[k]}")
        elif op == "replace":
            n = max(i2 - i1, j2 - j1)
            for d in range(n):
                i = i1 + d if i1 + d < i2 else None
                j = j1 + d if j1 + d < j2 else None
                if i is None or j is None:
                    print(f"\n--- structural {op} at old#{i1}:{i2} new#{j1}:{j2}")
                    continue
                co = canon_insns(fo[i][1], fo[i][0], so)
                cn = canon_insns(fn[j][1], fn[j][0], sn)
                if co != cn:
                    ndiff += 1
                    print(f"\n=== [{ndiff}] {fo[i][0]:#x} -> {fn[j][0]:#x} "
                          f"ins {len(co)} -> {len(cn)} ({len(cn)-len(co):+d}) "
                          f"[mnemonic-mismatch pair]")
        else:
            print(f"\n!!! structural {op} old#{i1}:{i2} new#{j1}:{j2} "
                  f"(function added/removed)")
    print(f"\ncanonical-different functions: {ndiff} (printed {shown})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
