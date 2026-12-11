#!/usr/bin/env python3
"""Find adrp+add xrefs to a VA inside a fileset kernelcache (numpy prefilter).

Usage: wave1_xref.py <kc> <target_va>
"""
import bisect
import os
import sys

import capstone
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import uc_paths  # noqa: E402
import funcstarts  # noqa: E402
from arm64_sweep import disasm_all  # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True
MD.skipdata = True


def main():
    path, tgt = sys.argv[1], int(sys.argv[2], 0)
    data = open(path, "rb").read()
    regions = uc_paths.kext_regions(data)
    _n, _b, st = funcstarts.decode(data, "com.apple.kernel")
    stl = sorted(st)
    page = tgt & ~0xFFF
    imm = tgt - page
    if not (0 <= imm < 0x1000):
        print("target not in a page-offset window")
        return
    for f0, f1, va, kn, sn in regions:
        if not sn.endswith("__text"):
            continue
        n = (f1 - f0) // 4
        if n <= 0:
            continue
        w = np.frombuffer(data, dtype="<u4", offset=f0, count=n)
        cand = np.nonzero(((w & 0xFF800000) == 0x91000000) &
                          (((w >> 10) & 0xFFF) == imm))[0]
        for i in cand.tolist():
            ains = va + i * 4
            s = max(f0, f0 + i * 4 - 16)
            win = list(disasm_all(MD, data[s:f0 + i * 4 + 4], va + (s - f0)))
            reg = None
            for x in win:
                if x.address == ains and x.mnemonic == "add":
                    reg = x.reg_name(x.operands[0].reg)
            if reg is None:
                continue
            found = False
            for k in range(len(win) - 1, -1, -1):
                x = win[k]
                if x.address >= ains:
                    continue
                if x.mnemonic == "adrp" and x.reg_name(x.operands[0].reg) == reg \
                        and (x.operands[1].imm & 0xFFFFFFFFFFFFFFFF) == page:
                    found = True
                    break
                if x.mnemonic in ("adrp", "add", "ldr", "b", "bl", "ret", "cbz"):
                    break
            if found:
                j = bisect.bisect_right(stl, ains) - 1
                fn = stl[j] if j >= 0 else None
                print("%#x [%s] fn=%s" % (ains, kn, hex(fn) if fn else "?"))


if __name__ == "__main__":
    main()
