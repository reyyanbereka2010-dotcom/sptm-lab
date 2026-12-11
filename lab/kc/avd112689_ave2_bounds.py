#!/usr/bin/env python3
"""
[INPUT]: two kernelcaches plus a kext name. Reuses loose()/align()/load_kext()
         from kext_semdiff (lab/kc) and capstone.
[OUTPUT]: for every function pair whose loose body changed, the multiset of
          `cmp/cmn` immediates in a caller-supplied bound set, OLD vs NEW, and
          the pairs where NEW carries a bound immediate that OLD lacked.
[POS]: the CVE-2026-112689 fix is a set of HEVC SPS/RPS bounds. The fixed kext
       adds `cmp #K` sites; this tool finds exactly which functions gained which
       K, so the guarded array access can then be dumped directly. kext_semdiff
       reports total cmp counts only, which cannot separate "gained a bound"
       from "lost a different compare".

Usage:
  avd112689_ave2_bounds.py <old> <new> <kext> [--bounds 0x10,0x11,0x40,0x41,0x6,0x7]
"""
import os
import sys

import capstone

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.dirname(_HERE))

from kext_semdiff import align, bodies, load_kext, loose  # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True


def bound_imms(body, base, bounds):
    """Set of `cmp/cmn` immediates in `bounds` used in this function body."""
    out = {}
    for x in MD.disasm(body, base):
        if x.mnemonic not in ("cmp", "cmn") or not x.operands:
            continue
        last = x.operands[-1]
        if last.type == capstone.arm64.ARM64_OP_IMM and last.imm in bounds:
            out[last.imm] = out.get(last.imm, 0) + 1
    return out


def main(argv):
    po, pn, name = argv[0], argv[1], argv[2]
    bounds = {0x10, 0x11, 0x40, 0x41, 0x6, 0x7}
    if "--bounds" in argv:
        bounds = {int(v, 0) for v in argv[argv.index("--bounds") + 1].split(",")}
    vo, to, oo = load_kext(po, name)
    vn, tn, on = load_kext(pn, name)
    bo, bn = bodies(to, oo), bodies(tn, on)
    print(f"{name}: funcs {len(bo)} -> {len(bn)}, "
          f"__text {len(to):#x} -> {len(tn):#x}")
    gained = []
    for kind, i, j in align(bo, bn, loose):
        if kind != "pair":
            continue
        lo = loose(bo[i][1], vo + bo[i][0])
        ln = loose(bn[j][1], vn + bn[j][0])
        if lo == ln:
            continue
        o = bound_imms(bo[i][1], vo + bo[i][0], bounds)
        n = bound_imms(bn[j][1], vn + bn[j][0], bounds)
        extra = {k: n[k] for k in n if n.get(k, 0) > o.get(k, 0)}
        if extra:
            gained.append((vo + bo[i][0], vn + bn[j][0],
                           len(lo), len(ln), o, n, extra))
    print(f"functions that gained a bound: {len(gained)}")
    for ova, nva, lo, ln, o, n, extra in gained:
        print(f"  {ova:#x} -> {nva:#x}  ins {lo}->{ln}  "
              f"gained {{{{ {', '.join(f'{k:#x}' for k in sorted(extra))} }}}}"
              f"  (old bounds {sorted(o)} new bounds {sorted(n)})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
