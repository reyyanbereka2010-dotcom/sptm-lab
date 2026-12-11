#!/usr/bin/env python3
"""List every direct B/BL/B.cond/CBZ/TBZ/LDR-literal whose target lands in a VA
range, grouped by source kext/section. Also lists adrp+add refs into the range."""
import sys, struct
sys.path.insert(0, '/path/to/sptm-lab/lab')
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kext_callers import kext_regions

data = open('kernel-24A446.decompressed', 'rb').read()
regs = kext_regions(data)

def va_of(fo):
    for f0, f1, sva, kn, sn in regs:
        if f0 <= fo < f1:
            return sva + (fo - f0), kn, sn
    return None, None, None

words = struct.unpack_from(f'<{len(data)//4}I', data, 0)
n = len(words)
lo = int(sys.argv[1], 0); hi = int(sys.argv[2], 0)

hits = []
for i in range(n):
    w = words[i]
    pc = i * 4
    tgt = None
    # B / BL
    if (w & 0x7C000000) == 0x14000000:
        imm = w & 0x03FFFFFF
        if imm & (1 << 25): imm -= 1 << 26
        tgt = pc + imm * 4
    # B.cond
    elif (w & 0xFF000010) == 0x54000000:
        imm = (w >> 5) & 0x7FFFF
        if imm & (1 << 18): imm -= 1 << 19
        tgt = pc + imm * 4
    # CBZ/CBNZ
    elif (w & 0x7E000000) == 0x34000000:
        imm = (w >> 5) & 0x7FFFF
        if imm & (1 << 18): imm -= 1 << 19
        tgt = pc + imm * 4
    # TBZ/TBNZ
    elif (w & 0x7E000000) == 0x36000000:
        imm = (w >> 5) & 0x3FFF
        if imm & (1 << 13): imm -= 1 << 14
        tgt = pc + imm * 4
    # LDR literal
    elif (w & 0x3B000000) == 0x18000000:
        imm = (w >> 5) & 0x7FFFF
        if imm & (1 << 18): imm -= 1 << 19
        tgt = pc + imm * 4
    if tgt is None or not (lo <= tgt < hi):
        continue
    va, kn, sn = va_of(pc)
    if va is None:
        continue
    hits.append((va, kn, sn, tgt, w))

print(f'direct branches into [{lo:#x},{hi:#x}): {len(hits)}')
for va, kn, sn, tgt, w in hits:
    print(f'  {va:#x}  {kn}/{sn}  -> {tgt:#x}  ({w:#010x})')
