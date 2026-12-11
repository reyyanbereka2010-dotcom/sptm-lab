#!/usr/bin/env python3
"""Find code that materialises a VA with adrp + 1..3 ADD immediates (handles the
`adrp xN,page ; add xN,#a ; add xN,#b` form used for PAC'd vtable installs).

Usage: adrp_multi.py <target-va> [minadds]
"""
import sys, struct
sys.path.insert(0, '/path/to/sptm-lab/lab')
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kext_callers import kext_regions

B = 0xfffffff007004000
data = open('kernel-24A446.decompressed', 'rb').read()
words = struct.unpack_from(f'<{len(data)//4}I', data, 0)
n = len(words)
target = int(sys.argv[1], 0)

def add_imm(w):
    if (w & 0x7F000000) in (0x11000000,):
        sh = (w >> 22) & 1
        return (((w >> 10) & 0xfff) << (12 if sh else 0)), (w >> 5) & 0x1f, w & 0x1f
    return None

hits = []
for i in range(n - 4):
    w = words[i]
    if (w & 0x9F000000) != 0x90000000:
        continue
    # ADRP: immlo bits 30:29, immhi 23:5
    immlo = (w >> 29) & 3
    immhi = (w >> 5) & 0x7ffff
    imm = (immhi << 2) | immlo
    if imm & (1 << 20):
        imm -= 1 << 21
    pc = B + i * 4
    page = (pc & ~0xfff) + (imm << 12)
    rn = w & 0x1f
    cur = page
    reg = rn
    for j in range(1, 4):
        a = add_imm(words[i + j])
        if not a:
            break
        off, rn2, rd = a
        if rn2 != reg:
            break
        cur += off
        reg = rd
        if cur == target:
            hits.append((pc, j))
            break

print(f'adrp+add refs to {target:#x}: {len(hits)}')
for pc, j in hits:
    kn = None
    for f0, f1, sva, kk, sn in kext_regions(data):
        if sva <= pc < sva + (f1 - f0):
            kn = (kk, sn)
            break
    print(f'   {pc:#x}  (adds={j})  {kn}')
