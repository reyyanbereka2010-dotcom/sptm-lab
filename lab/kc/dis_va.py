#!/usr/bin/env python3
"""Disassemble a raw VA range in a flat kernelcache.

Usage: dis_va.py <kernelcache> <VA-hex> [n_insns] [label]
Core-kernel convention here: VA = fileoff + KB, KB = 0xfffffff007004000.
Prints capstone text with `bl`/`b` targets resolved to absolute VA.
"""
import os
import sys

import capstone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
from arm64_sweep import disasm_all  # noqa: E402

KB = 0xfffffff007004000


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def main():
    path = sys.argv[1]
    if kcimage is not None:
        kcimage.guard(path)
    va = int(sys.argv[2], 16)
    n = int(sys.argv[3]) if len(sys.argv) > 3 else 120
    label = sys.argv[4] if len(sys.argv) > 4 else ""
    img = open(path, "rb").read()
    off = va - KB
    if off < 0 or off >= len(img):
        print("VA out of range", hex(va))
        return
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
    md.skipdata = True
    md.detail = True
    print(f"### {label} VA={hex(va)} fo={hex(off)} n={n}")
    count = 0
    for i in disasm_all(md, img[off:off + n * 4], va):
        ann = ""
        if i.mnemonic in ("bl", "b", "b.eq", "b.ne", "b.lo", "b.hs", "cbz", "cbnz",
                          "tbz", "tbnz") and i.operands and i.operands[-1].type == capstone.arm64.ARM64_OP_IMM:
            ann = "  -> %s" % hex(i.operands[-1].imm)
        print("  %012x  %-8s %s%s" % (i.address, i.mnemonic, i.op_str, ann))
        count += 1
        if i.mnemonic == "ret" and i.address > va + 8:
            break
    print("## emitted", count)


if __name__ == "__main__":
    main()
