#!/usr/bin/env python3
"""One-pass multi-xref: for each target VA, report
  (a) adrp+add code refs, (b) fixup-qword data refs pointing at it,
  (c) direct B/BL refs.
Targets may be given as exact VAs or as 'lo:hi' ranges (a target is 'hit' if in range)."""
import sys, struct
sys.path.insert(0, '/path/to/sptm-lab/lab')
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kext_callers import kext_regions

B = 0xfffffff007004000
data = open('kernel-24A446.decompressed', 'rb').read()
regs = kext_regions(data)

def va_of(fo):
    for f0, f1, sva, kn, sn in regs:
        if f0 <= fo < f1:
            return sva + (fo - f0), kn, sn
    return None, None, None

specs = []
for a in sys.argv[1:]:
    if ':' in a:
        lo, hi = a.split(':')
        specs.append((int(lo, 0), int(hi, 0), a))
    else:
        v = int(a, 0)
        specs.append((v, v, a))

def match(t):
    return [name for lo, hi, name in specs if lo <= t <= hi]

words = struct.unpack_from(f'<{len(data)//4}I', data, 0)
n = len(words)

res_adrp = {name: [] for _, _, name in specs}
res_data = {name: [] for _, _, name in specs}
res_br = {name: [] for _, _, name in specs}

def add_imm(w2):
    if (w2 & 0x7F000000) in (0x11000000, 0x51000000):
        sh = (w2 >> 22) & 1
        off = ((w2 >> 10) & 0xfff) << (12 if sh else 0)
        sub = (w2 & 0x7F000000) == 0x51000000
        return off, sub
    return None

for i in range(n):
    pc = i * 4 + B          # uniform fileoff -> VA map for this kernelcache
    w = words[i]
    # adrp
    if (w & 0x9F000000) == 0x90000000:
        immlo = (w >> 29) & 3
        immhi = (w >> 5) & 0x7ffff
        imm = (immhi << 2) | immlo
        if imm & (1 << 20): imm -= 1 << 21
        page = (pc & ~0xfff) + (imm << 12)
        rd = w & 0x1f
        cur = page
        for j in range(1, 4):
            if i + j >= n: break
            r = add_imm(words[i + j])
            if r is None: break
            off, sub = r
            if (words[i + j] & 0x1f) != rd: break
            cur = cur - off if sub else cur + off
            for name in match(cur):
                res_adrp[name].append((pc, cur))
    # branch
    tgt = None
    if (w & 0x7C000000) == 0x14000000:
        imm = w & 0x03FFFFFF
        if imm & (1 << 25): imm -= 1 << 26
        tgt = pc + imm * 4
    elif (w & 0xFF000010) == 0x54000000:
        imm = (w >> 5) & 0x7FFFF
        if imm & (1 << 18): imm -= 1 << 19
        tgt = pc + imm * 4
    if tgt is not None:
        for name in match(tgt):
            res_br[name].append(pc)
    # data fixup: chained qword lives at 8-aligned file offset = i*4 (i even);
    # low32 = words[i], high32 = words[i+1]; bit63 = high32 bit31.
    if (i % 2) == 0 and i + 1 < n and (words[i + 1] >> 31):
        t64 = B + (words[i] & 0xffffffff)
        for name in match(t64):
            res_data[name].append((pc, t64))

for name in res_adrp:
    print(f'== {name}')
    print(f'   adrp+add: {len(res_adrp[name])}  ', [(hex(a), hex(t)) for a, t in res_adrp[name][:16]])
    print(f'   data refs: {len(res_data[name])}  ', [(hex(a), hex(t)) for a, t in res_data[name][:16]])
    print(f'   direct branches: {len(res_br[name])}  ', [hex(x) for x in res_br[name][:16]])
