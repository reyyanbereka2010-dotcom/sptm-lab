#!/usr/bin/env python3
"""Find every site in a kext's __text that materialises a given VA via adrp/add.

Matches the standard PIC idiom:
    adrp xN, PAGE           (imm = page address)
    add  xN, xN, #OFF       (imm = page offset)

Prints each (va, reg, via) so the surrounding function can then be read.
Also reports bare `adrp xN, PAGE` for the page alone (callers that then index).

Usage: kext_adrp_of.py <kernel> <kext> <target-va-hex> [--page]
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import capstone  # noqa: E402
import kext_func_diff as K  # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("kernel")
    ap.add_argument("kext")
    ap.add_argument("target", type=lambda s: int(s, 0))
    ap.add_argument("--page", action="store_true", help="also match bare adrp to the page")
    a = ap.parse_args()

    data = open(a.kernel, "rb").read()
    _bid, sections, _regs = K.kext_sections(data, a.kext)
    tva = blob = None
    for (_kn, _seg, sn, f0, f1, va) in sections:
        if sn == "__text":
            tva, blob = va, data[f0:f1]
    if tva is None:
        raise SystemExit("no __text")

    page = a.target & ~0xFFF
    page_hits = []
    full_hits = []

    last_adrp = {}
    for insn in MD.disasm(blob, tva):
        m = insn.mnemonic
        if m == "adrp":
            reg = insn.operands[0].reg
            imm = insn.operands[1].imm & 0xFFFFFFFFFFFFFFFF
            last_adrp[reg] = (insn.address, imm)
            if imm == page:
                page_hits.append((insn.address, reg, "adrp-page"))
        elif m == "add" and len(insn.operands) >= 3 and insn.operands[1].type == capstone.arm64.ARM64_OP_REG:
            src = insn.operands[1].reg
            if src in last_adrp:
                imm = insn.operands[2].imm & 0xFFFFFFFFFFFFFFFF
                va = (last_adrp[src][1] + imm) & 0xFFFFFFFFFFFFFFFF
                if va == a.target:
                    full_hits.append((insn.address, insn.operands[0].reg, "adrp+add"))
            # invalidate only when overwriting the same reg
            if insn.operands[0].reg == src:
                last_adrp.pop(src, None)
        else:
            # any other write to a reg invalidates its cached adrp
            try:
                for op in insn.operands:
                    if op.type == capstone.arm64.ARM64_OP_REG and op.access & capstone.arm64.ARM64_OP_ACCESS_WRITE:
                        last_adrp.pop(op.reg, None)
            except Exception:
                pass

    print(f"# {a.kext}: adrp+add -> {a.target:#x}: {len(full_hits)}")
    for pc, reg, via in full_hits:
        print(f"  {pc:#018x}:  {via} x{reg}")
    if a.page:
        print(f"# {a.kext}: bare adrp page {page:#x}: {len(page_hits)}")
        for pc, reg, via in page_hits:
            print(f"  {pc:#018x}:  {via}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
