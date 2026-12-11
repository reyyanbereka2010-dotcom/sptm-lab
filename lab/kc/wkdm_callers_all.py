#!/usr/bin/env python3
"""Find all PC-relative branch callers (B and BL) of target VAs, whole kernel.

BL = 0b100101 imm26 ; B = 0b000101 imm26 (both PC-relative, signed word).
Also reports ADRP+ADD materializations of the exact VA (function pointer use).
"""
import struct
import sys

KC = sys.argv[1] if len(sys.argv) > 1 else "lab/kc/kernel-24A446.decompressed"
BASE = 0xFFFFFFF007004000
targets = [int(a, 16) for a in sys.argv[2:]]
d = open(KC, "rb").read()
N = len(d) // 4
words = struct.unpack_from(f"<{N}I", d, 0)

hits = {t: [] for t in targets}
for i in range(N):
    w = words[i]
    op = w >> 26
    va = i * 4 + BASE
    if op == 0b100101 or op == 0b000101:
        imm = w & 0x03FFFFFF
        if imm & (1 << 25):
            imm -= 1 << 26
        tgt = va + imm * 4
        if tgt in hits:
            kind = "BL" if op == 0b100101 else "B "
            hits[tgt].append((va, kind))
    # adrp: op=1 immlo[30:29] immhi[23:5]
    if (w & 0x9F000000) == 0x90000000:
        ip = (i - 1) % N  # not robust across boundaries, use linear
        continue

# adrp+add pair scan for exact VA materialization
def adrp_target(w, pc):
    immlo = (w >> 29) & 3
    immhi = (w >> 5) & 0x7FFFF
    imm = (immhi << 2) | immlo
    if imm & (1 << 20):
        imm -= 1 << 21
    return (pc & ~0xFFF) + (imm << 12)

add_hits = {t: [] for t in targets}
for i in range(N - 1):
    w = words[i]
    if (w & 0x9F000000) != 0x90000000:
        continue
    pc = i * 4 + BASE
    page = adrp_target(w, pc)
    rd = w & 0x1F
    w1 = words[i + 1]
    # ADD xRd, xRn, #imm12  (64-bit) 0x91000000 | imm12<<10 | Rn<<5 | Rd
    if (w1 & 0xFFC00000) == 0x91000000 and (w1 & 0x1F) == rd:
        imm12 = (w1 >> 10) & 0xFFF
        va = page + imm12
        if va in add_hits:
            add_hits[va].append((pc, (w1 >> 5) & 0x1F))

for t in targets:
    print(f"### target {t:#x}")
    for va, kind in hits[t]:
        print(f"   {kind} from {va:#x}")
    for pc, rn in add_hits[t]:
        print(f"   adrp+add x{rn} at {pc:#x}")
    if not hits[t] and not add_hits[t]:
        print("   (no direct branch or materialization found)")
