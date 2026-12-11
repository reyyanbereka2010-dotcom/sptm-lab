#!/usr/bin/env python3
"""List all adrp sites targeting the compressor config page 0xad36000, with context.
Used to find who initializes the mode field at [0xad36000+0x3d4].
"""
import struct
import sys

sys.path.insert(0, "lab/kc")
import capstone

BASE = 0xFFFFFFF007004000
KC = sys.argv[1] if len(sys.argv) > 1 else "lab/kc/kernel-24A446.decompressed"
PAGE = int(sys.argv[2], 16) if len(sys.argv) > 2 else 0xFFFFFFF00AD36000
d = open(KC, "rb").read()
N = len(d) // 4
words = struct.unpack_from(f"<{N}I", d, 0)
md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)

LOW = 0x9F000000
PAGEOP = 0x90000000
sites = []
for i in range(N):
    w = words[i]
    if (w & LOW) != PAGEOP:
        continue
    immlo = (w >> 29) & 3
    immhi = (w >> 5) & 0x7FFFF
    imm = (immhi << 2) | immlo
    if imm & (1 << 20):
        imm -= 1 << 21
    pc = i * 4 + BASE
    if (pc & ~0xFFF) + (imm << 12) == PAGE:
        sites.append(pc)

print(f"adrp sites targeting {PAGE:#x}: {len(sites)}")
for pc in sites:
    fo = pc - BASE
    seq = d[fo:fo + 48]
    print(f"--- adrp at {pc:#x}")
    for insn in md.disasm(seq, pc):
        print(f"   {insn.address:#018x}: {insn.mnemonic:8s} {insn.op_str}")
