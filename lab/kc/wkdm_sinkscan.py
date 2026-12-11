#!/usr/bin/env python3
"""Sink enumeration + mode-global setter hunt.

(a) find every `ldrh wT,[xR],#2` (post-index, imm9=2) in the kernel and show
    the next 3 instructions, flagging those where a register-offset store
    `str wZ,[xM,xT]` uses the loaded register as index (record-apply loops).
(b) find writers of the compressor mode global at VA 0xfffffff00ad363d4
    (adrp #0xad36000 within +-8 insns before a str ..., [xN, #0x3d4]).
"""
import struct
import sys

sys.path.insert(0, "lab/kc")
import capstone
from dis_va import build_segments, va2fo

BASE = 0xFFFFFFF007004000
KC = sys.argv[1] if len(sys.argv) > 1 else "lab/kc/kernel-24A446.decompressed"
d = open(KC, "rb").read()
N = len(d) // 4
words = struct.unpack_from(f"<{N}I", d, 0)
md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)

def is_ldrh_post2(w):
    return (w & 0xFFFFFC00) == 0x78402400

print("== (a) ldrh post-index +2 sites and context ==")
for i in range(N):
    w = words[i]
    if not is_ldrh_post2(w):
        continue
    rt = w & 0x1F
    va = i * 4 + BASE
    seq = b"".join(struct.pack("<I", x) for x in words[i:i + 4])
    insns = list(md.disasm(seq, va))
    # classify: find str with register offset that indexes by w<rt>
    follow = []
    flagged = False
    for insn in insns[1:]:
        follow.append(f"{insn.mnemonic} {insn.op_str}")
        if insn.mnemonic == "str" and f"x{rt}]" in insn.op_str and insn.op_str.count("x") >= 2:
            flagged = True
    tag = "  <== RECORD-APPLY" if flagged else ""
    print(f"{va:#018x}: {insns[0].mnemonic} {insns[0].op_str}{tag}")
    for f in follow:
        print(f"        {f}")

print()
print("== (b) writers of mode global 0xfffffff00ad363d4 ==")
# adrp masks
for i in range(N - 8):
    w = words[i]
    if (w & 0x9F000000) != 0x90000000:
        continue
    immlo = (w >> 29) & 3
    immhi = (w >> 5) & 0x7FFFF
    imm = (immhi << 2) | immlo
    if imm & (1 << 20):
        imm -= 1 << 21
    pc = i * 4 + BASE
    page = (pc & ~0xFFF) + (imm << 12)
    if page != 0xFFFFFFF00AD36000:
        continue
    rd = w & 0x1F
    for k in range(1, 9):
        w2 = words[i + k]
        # str w?,[x?,#0x3d4] : STR imm unsigned 0xB9000000 | imm12<<10 | Rn<<5 | Rt
        if (w2 & 0xFFC00000) == 0xB9000000:
            rn = (w2 >> 5) & 0x1F
            if rn == rd and ((w2 >> 10) & 0xFFF) == 0x3D4:
                rt = w2 & 0x1F
                print(f"  str w{rt},[x{rn},#0x3d4] at {(i+k)*4+BASE:#x} (adrp at {pc:#x})")
        # strb variant
        if (w2 & 0xFFC00000) == 0x39000000:
            rn = (w2 >> 5) & 0x1F
            if rn == rd and ((w2 >> 10) & 0xFFF) == 0x3D4:
                rt = w2 & 0x1F
                print(f"  strb w{rt},[x{rn},#0x3d4] at {(i+k)*4+BASE:#x} (adrp at {pc:#x})")
