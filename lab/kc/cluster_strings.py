#!/usr/bin/env python3
"""List __cstring strings referenced (adrp[+add]) by code in a VA range."""
import sys, struct
sys.path.insert(0, '/path/to/sptm-lab/lab')
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kext_callers import kext_regions

data = open('kernel-24A446.decompressed', 'rb').read()
regs = kext_regions(data)
cstr = [r for r in regs if r[3] == 'com.apple.AGXG14P' and r[4] == '__cstring'][0]
cstr0, cstr1, cstrva = cstr[0], cstr[1], cstr[2]

def va2fo(va):
    for f0, f1, sva, kn, sn in regs:
        if sva <= va < sva + (f1 - f0):
            return f0 + (va - sva), kn, sn
    return None, None, None

def cstring_at(va):
    if not (cstrva <= va < cstrva + (cstr1 - cstr0)):
        return None
    fo = cstr0 + (va - cstrva)
    s = data[fo:fo + 96].split(b'\x00')[0]
    if len(s) < 3:
        return None
    return s.decode('latin1')

lo = int(sys.argv[1], 0); hi = int(sys.argv[2], 0)
res = {}
for va in range(lo, hi, 4):
    fo, kn, sn = va2fo(va)
    if fo is None or not sn.endswith('__text'):
        continue
    w = struct.unpack_from('<I', data, fo)[0]
    if (w & 0x9F000000) != 0x90000000:
        continue
    immlo = (w >> 29) & 3
    immhi = (w >> 5) & 0x7ffff
    imm = (immhi << 2) | immlo
    if imm & (1 << 20):
        imm -= 1 << 21
    page = (va & ~0xfff) + (imm << 12)
    for j in range(1, 4):
        if va + 4 * j >= hi:
            break
        fo2 = fo + 4 * j
        w2 = struct.unpack_from('<I', data, fo2)[0]
        if (w2 & 0x7F000000) == 0x11000000:
            sh = (w2 >> 22) & 1
            off = ((w2 >> 10) & 0xfff) << (12 if sh else 0)
            s = cstring_at(page + off)
            if s:
                res.setdefault(s, []).append(va)
for s, sites in sorted(res.items()):
    print(f'{s!r}   <- {[hex(x) for x in sites[:4]]}')
