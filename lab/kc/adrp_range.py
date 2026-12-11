#!/usr/bin/env python3
"""All adrp+add references whose computed target falls in a VA range,
reporting the code address and resolved target."""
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
kextfilter = sys.argv[3] if len(sys.argv) > 3 else 'com.apple.AGXG14P'

def add_imm(w2):
    if (w2 & 0x7F000000) in (0x11000000, 0x51000000):
        sh = (w2 >> 22) & 1
        off = ((w2 >> 10) & 0xfff) << (12 if sh else 0)
        sub = (w2 & 0x7F000000) == 0x51000000
        return off, sub
    return None

res = []
for i in range(n):
    w = words[i]
    if (w & 0x9F000000) != 0x90000000:
        continue
    fo = i * 4
    pc, kn, sn = va_of(fo)
    if pc is None or kn != kextfilter or not sn.endswith('__text'):
        continue
    immlo = (w >> 29) & 3
    immhi = (w >> 5) & 0x7ffff
    imm = (immhi << 2) | immlo
    if imm & (1 << 20): imm -= 1 << 21
    page = (pc & ~0xfff) + (imm << 12)
    cur = page
    rd_adrp = w & 0x1f
    for j in range(1, 4):
        if i + j >= n: break
        r = add_imm(words[i + j])
        if r is None: break
        off, sub = r
        rd2 = words[i + j] & 0x1f
        if rd2 != rd_adrp: break
        cur = cur - off if sub else cur + off
        if lo <= cur < hi:
            res.append((pc, cur))
            break
res.sort()
print(f'refs into [{lo:#x},{hi:#x}) from {kextfilter}: {len(res)}')
for pc, t in res:
    print(f'  code {pc:#x} -> {t:#x}')
