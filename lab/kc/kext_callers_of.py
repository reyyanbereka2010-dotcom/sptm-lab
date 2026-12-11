#!/usr/bin/env python3
"""List every `bl`/`b` in a kext's __text that targets a given VA.

Pure arithmetic over the 4-byte instruction stream; no disassembler needed.

Usage: kext_callers_of.py <kernel> <kext> <target-va-hex> [--all]
       (--all also prints non-branch instructions whose pc range matches)
"""
import argparse
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import kext_func_diff as K  # noqa: E402

BL = 0x94000000
B = 0x14000000
MASK = 0xFC000000


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("kernel")
    ap.add_argument("kext")
    ap.add_argument("target", type=lambda s: int(s, 0))
    a = ap.parse_args()

    data = open(a.kernel, "rb").read()
    _bid, sections, _regs = K.kext_sections(data, a.kext)
    tva = blob = None
    for (_kn, _seg, sn, f0, f1, va) in sections:
        if sn == "__text":
            tva, blob = va, data[f0:f1]
    if tva is None:
        raise SystemExit("no __text")

    hits = []
    for o in range(0, len(blob) - 3, 4):
        w = struct.unpack_from("<I", blob, o)[0]
        if (w & MASK) not in (BL, B):
            continue
        imm = w & 0x03FFFFFF
        if imm & 0x02000000:
            imm -= 0x04000000
        pc = tva + o
        tgt = (pc + (imm << 2)) & 0xFFFFFFFFFFFFFFFF
        if tgt == a.target:
            hits.append((pc, "bl" if (w & MASK) == BL else "b"))

    print(f"# {a.kext}: {len(hits)} branch(es) -> {a.target:#x}")
    for pc, mn in hits:
        print(f"{pc:#018x}:  {mn}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
