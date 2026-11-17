#!/usr/bin/env python3
"""Find adrp+add references to a VA, and the functions containing them.

Written after a shell-quoting disaster, and to answer one specific question
cheaply: *which class owns this data*? An IOExternalMethodDispatch table is
referenced from the class's own dispatch method, so locating the referencing
function and then asking which vtable contains it pins the owner — instead of
guessing from address adjacency.

Usage:
  adrp_refs.py <kernel.decompressed> <kext> <target-va>
"""
import argparse
import bisect
import os
import sys

import capstone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kext_func_diff import get_section, kext_sections    # noqa: E402
from funcstarts import decode as decode_funcstarts       # noqa: E402
from arm64_sweep import disasm_all                       # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kernel")
    ap.add_argument("kext")
    ap.add_argument("target")
    ap.add_argument("--lookahead", type=int, default=6)
    args = ap.parse_args(argv)

    want = int(args.target, 16)
    data = open(args.kernel, "rb").read()
    _n, sections, _r = kext_sections(data, args.kext)
    taddr, text = get_section(data, sections, "__TEXT_EXEC", "__text")
    if not text:
        taddr, text = get_section(data, sections, "__TEXT", "__text")
    _kn, _b, starts = decode_funcstarts(data, args.kext)
    sst = sorted(starts)

    insns = list(disasm_all(MD, text, taddr))
    print(f"kernel : {args.kernel}")
    print(f"kext   : {args.kext}   target {want:#x}   {len(insns)} insns")

    hits = 0
    for i, ins in enumerate(insns):
        if ins.mnemonic != "adrp":
            continue
        try:
            page = ins.operands[1].imm
            dst = ins.reg_name(ins.operands[0].reg)
        except Exception:
            continue
        for j in range(i + 1, min(i + 1 + args.lookahead, len(insns))):
            nxt = insns[j]
            if nxt.mnemonic in ("adrp", "b", "bl", "ret", "br", "blr"):
                break
            if nxt.mnemonic != "add" or len(nxt.operands) != 3:
                continue
            try:
                if nxt.reg_name(nxt.operands[1].reg) != dst:
                    continue
                if page + nxt.operands[2].imm != want:
                    continue
            except Exception:
                continue
            hits += 1
            k = bisect.bisect_right(sst, nxt.address) - 1
            fn = sst[k] if k >= 0 else None
            print(f"  ref at {nxt.address:#x}   enclosing function {fn and hex(fn)}")
    print(f"total references: {hits}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
