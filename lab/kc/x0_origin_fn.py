#!/usr/bin/env python3
"""Disassemble the function containing a VA inside a kernelcache kext.

Finds the enclosing ARM64e function by scanning backwards for a `bti c`
prologue (0xd503245f), disassembles forward to the next prologue, and marks
`[reg, #disp]` accesses and `bl`/`b` targets so field origin can be read off.

Usage:
  x0_origin_fn.py <kernel> <kext> <va-hex> [--disp 0xd8] [--len N]
  x0_origin_fn.py <kernel> <kext> <va-hex> --raw N   (just N insns from VA)
"""
import argparse
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import capstone  # noqa: E402
import kext_func_diff as K  # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True
BTI_C = 0xD503245F


def text_region(data, kext):
    _bid, sections, _regs = K.kext_sections(data, kext)
    for (_kn, _seg, sn, f0, f1, va) in sections:
        if sn == "__text":
            return va, data[f0:f1]
    raise SystemExit("no __text")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("kernel")
    ap.add_argument("kext")
    ap.add_argument("va", type=lambda s: int(s, 0))
    ap.add_argument("--disp", type=lambda s: int(s, 0), default=0)
    ap.add_argument("--len", type=int, default=0)
    ap.add_argument("--raw", type=int, default=0)
    a = ap.parse_args()

    data = open(a.kernel, "rb").read()
    tva, blob = text_region(data, a.kext)
    off = a.va - tva
    if not (0 <= off < len(blob)):
        raise SystemExit(f"VA {a.va:#x} outside __text [{tva:#x},{tva+len(blob):#x})")

    if a.raw:
        start = off
        end = min(len(blob), off + a.raw * 4)
    else:
        # find function prologue: scan backwards for bti c
        i = off
        while i >= 4 and struct.unpack_from("<I", blob, i)[0] != BTI_C:
            i -= 4
        start = i
        # forward to next prologue
        j = start + 4
        end = len(blob)
        while j < len(blob) - 3:
            if struct.unpack_from("<I", blob, j)[0] == BTI_C:
                end = j
                break
            j += 4
        if a.len:
            end = min(end, start + a.len * 4)

    fstart = tva + start
    print(f"# function [{tva+start:#x} .. {tva+end:#x})  (len {(end-start)//4} insns)")
    hits = []
    for insn in MD.disasm(blob[start:end], tva + start):
        mark = ""
        # mem operand with the interesting disp?
        for op in insn.operands:
            if op.type == capstone.arm64.ARM64_OP_MEM and op.mem.disp == a.disp and a.disp:
                mark = "   <== +%#x access" % a.disp
        # branch target
        if insn.mnemonic in ("bl", "b", "b.eq", "b.ne", "cbz", "cbnz") and insn.op_str.startswith("#"):
            try:
                t = int(insn.op_str[1:], 0)
                mark += "  -> %#x" % t
            except ValueError:
                pass
        print(f"{insn.address:#018x}:  {insn.mnemonic:8s} {insn.op_str}{mark}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
