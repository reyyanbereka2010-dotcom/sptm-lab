#!/usr/bin/env python3
"""
[INPUT]: two kernelcaches, a kext, and two function VAs (one per side).
         Reuses kext_sections/get_section (lab/kc/kext_func_diff) and
         decode (lab/kc/funcstarts) for exact bounds, capstone for disassembly.
[OUTPUT]: an aligned, immediates-PRESERVED instruction diff of the two
          functions, plus the raw changed byte windows.
[POS]: kext_semdiff.py folds every immediate to #N, so a fix that only changes
       a comparison constant is invisible to it. This tool keeps the immediates
       and is what decides whether a delta is a real bounds-check change or a
       recompile artifact.

Usage:
  avd112689_pair.py <old_kc> <new_kc> <kext> <old_va> <new_va>
"""
import difflib
import os
import sys

import capstone

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.dirname(_HERE))

from kext_func_diff import get_section, kext_sections   # noqa: E402
from funcstarts import decode as decode_starts          # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True
BTI_C = 0xD503245F


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def load(path, name):
    data = open(path, "rb").read()
    _n, secs, _rng = kext_sections(data, name)
    va, text = get_section(data, secs, "__TEXT_EXEC", "__text")
    if not text:
        va, text = get_section(data, secs, "__TEXT", "__text")
    starts = []
    try:
        _nm, _base, s = decode_starts(data, name)
        starts = sorted({x - va for x in s if va <= x < va + len(text)})
    except SystemExit:
        starts = [i for i in range(0, len(text) - 3, 4)
                  if int.from_bytes(text[i:i + 4], "little") == BTI_C]
    return va, text, starts


def body_at(text, starts, va, tva):
    target = va - tva
    idx = None
    for k, i in enumerate(starts):
        if i == target:
            idx = k
            break
    if idx is None:
        for k, i in enumerate(starts):
            if i <= target:
                idx = k
            else:
                break
    i = starts[idx]
    end = starts[idx + 1] if idx + 1 < len(starts) else len(text)
    return tva + i, text[i:end]


def ins(body, base):
    return [(x.address, int.from_bytes(body[k * 4:k * 4 + 4], "little"),
             f"{x.mnemonic} {x.op_str}".strip())
            for k, x in enumerate(MD.disasm(body, base))]


def main(argv):
    po, pn, name, ova, nva = argv[0], argv[1], argv[2], int(argv[3], 16), int(argv[4], 16)
    if kcimage is not None:
        kcimage.guard_pair(po, pn)
    vo, to, so = load(po, name)
    vn, tn, sn = load(pn, name)
    oba, ob = body_at(to, so, ova, vo)
    nba, nb = body_at(tn, sn, nva, vn)
    oi, ni = ins(ob, oba), ins(nb, nba)
    print(f"# OLD {po}")
    print(f"#   fn {oba:#x}  {len(oi)} insns  {len(ob):#x} bytes")
    print(f"# NEW {pn}")
    print(f"#   fn {nba:#x}  {len(ni)} insns  {len(nb):#x} bytes")
    os_lines = [x[2] for x in oi]
    ns_lines = [x[2] for x in ni]
    sm = difflib.SequenceMatcher(a=os_lines, b=ns_lines, autojunk=False)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        tag = {"equal": "=", "replace": "~", "delete": "-", "insert": "+"}[op]
        print(f"[{tag}] old {i1}:{i2}  new {j1}:{j2}")
        for k in range(i1, i2):
            a, w, t = oi[k]
            print(f"   O {k:4d} {a:#014x} {w:08x}  {t}")
        for k in range(j1, j2):
            a, w, t = ni[k]
            print(f"   N {k:4d} {a:#014x} {w:08x}  {t}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
