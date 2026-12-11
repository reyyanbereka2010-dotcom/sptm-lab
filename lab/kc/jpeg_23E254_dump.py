#!/usr/bin/env python3
"""Dump AppleJPEGDriver 23E254 handler bodies and the supporting alloc helper."""
import os
import struct
import sys

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN
from capstone.arm64 import ARM64_OP_IMM

HERE = os.path.dirname(os.path.abspath(__file__))
LAB = os.path.dirname(HERE)
ROOT = os.path.dirname(LAB)
sys.path.insert(0, LAB)
from kext_callers import kext_regions  # noqa: E402

KB = 0xFFFF_FFF0_0700_4000
KC = os.path.join(ROOT, "lab", "kc", "23E254", "23E254__iPhone17,5",
                  "kernelcache.release.iPhone17,5")
data = open(KC, "rb").read()
regions = kext_regions(data)
md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
md.detail = True


def foff(va):
    for f0, f1, v0, kn, sn in regions:
        if v0 <= va < v0 + (f1 - f0):
            return f0 + (va - v0)
    return None


def dump(va, n, tag=""):
    fo = foff(va)
    print(f"==== {tag} 0x{va:x} ({n} bytes) ====")
    for i in md.disasm(data[fo:fo + n], va):
        ann = ""
        if i.mnemonic in ("bl", "b") and i.operands and \
                i.operands[0].type == ARM64_OP_IMM:
            ann = "  ; -> 0x%x" % i.operands[0].imm
        print(f"  {i.address:016x} {i.mnemonic:<7} {i.op_str}{ann}")


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    if which in ("all", "helper"):
        dump(0xFFFF_FFF0_08D3_6C44, 0x180, "alloc/copy helper")
    if which in ("all", "sel7"):
        dump(0xFFFF_FFF0_08D3_7670, 0x260, "sel7 handler")
    if which in ("all", "sel4"):
        dump(0xFFFF_FFF0_08D3_71D4, 0x1a0, "sel4 handler")
