#!/usr/bin/env python3
"""For code in a VA range, list every adrp(+add) computed target with the target's
kext/section. Useful to spot referenced tables and their contents."""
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

def fo_of(va):
    for f0, f1, sva, kn, sn in regs:
        if sva <= va < sva + (f1 - f0):
            return f0 + (va - sva), kn, sn
    return None, None, None

words = struct.unpack_from(f'<{len(data)//4}I', data, 0)
n = len(words)
lo = int(sys.argv[1], 0); hi = int(sys.argv[2], 0)

def add_imm(w2):
    if (w2 & 0x7F000000) in (0x11000000, 0x51000000):
        sh = (w2 >> 22) & 1
        off = ((w2 >> 10) & 0xfff) << (12 if sh else 0)
        sub = (w2 & 0x7F000000) == 0x51000000
        return off, sub
    return None

res = {}
i0 = None
for i in range(n):
    pc = i * 4
    va, kn, sn = va_of(pc)
    if va is None or not (lo <= va < hi):
        continue
    w = words[i]
    if (w & 0x9F000000) != 0x90000000:
        continue
    immlo = (w >> 29) & 3
    immhi = (w >> 5) & 0x7ffff
    imm = (immhi << 2) | immlo
    if imm & (1 << 20): imm -= 1 << 21
    page = (pc & ~0xfff) + (imm << 12)
    rd = w & 0x1f
    cur = page
    ok = True
    for j in range(1, 4):
        if i + j >= n: break
        r = add_imm(words[i + j])
        if r is None: break
        off, sub = r
        if (words[i + j] & 0x1f) != rd: break
        cur = cur - off if sub else cur + off
        ok = False
        # record with the greatest extent reached
        res.setdefault((pc, cur), True)
print(f'code in [{lo:#x},{hi:#x}): adrp(+add) targets (dedup by (site,target))')
for (pc, t) in sorted(res):
    _, kn2, sn2 = fo_of(t)
    print(f'  {pc:#x} -> {t:#x}  {kn2}/{sn2}')
