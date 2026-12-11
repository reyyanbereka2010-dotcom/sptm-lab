#!/usr/bin/env python3
"""Find code that materialises a VA (adrp + one/two adds) in the kernelcache."""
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

def add_imm(w2):
    """Return (imm, is_add) for ADD/SUB immediate 64-bit, else None."""
    if (w2 & 0x7F000000) == 0x11000000:
        sh = (w2 >> 22) & 1
        imm12 = (w2 >> 10) & 0xfff
        off = imm12 << (12 if sh else 0)
        return off, True
    if (w2 & 0x7F000000) == 0x51000000:
        sh = (w2 >> 22) & 1
        imm12 = (w2 >> 10) & 0xfff
        off = imm12 << (12 if sh else 0)
        return off, False
    return None

words = struct.unpack_from(f'<{len(data)//4}I', data, 0)
n = len(words)
target = int(sys.argv[1], 0)
hits = []
for i in range(n):
    w = words[i]
    if (w & 0x9F000000) != 0x90000000:
        continue
    fo = i * 4
    pc, kn, sn = va_of(fo)
    if pc is None:
        continue
    immlo = (w >> 29) & 3
    immhi = (w >> 5) & 0x7ffff
    imm = (immhi << 2) | immlo
    if imm & (1 << 20):
        imm -= 1 << 21
    page = (pc & ~0xfff) + (imm << 12)
    rd = w & 0x1f
    cur = page
    ok = False
    for j in range(1, 4):
        if i + j >= n:
            break
        r = add_imm(words[i + j])
        if r is None:
            break
        off, isadd = r
        cur = cur + off if isadd else cur - off
        if cur == target:
            ok = True
            break
    if ok:
        hits.append(pc)
print(f'adrp+add refs to {target:#x}: {len(hits)}')
for pc in hits:
    v, kn, sn = va_of(None) if False else (None, None, None)
    v, kn, sn = va_of([f for f0,f1,sva,k,s in regs if sva<=pc<sva+(f1-f0)][0]) if False else (None,None,None)
    # simpler:
    v, kn, sn = next(((sva+(pc-sva), k, s) for f0,f1,sva,k,s in regs if sva<=pc<sva+(f1-f0)), (None,None,None))
    print(f'  {pc:#x}  {kn}/{sn}')
