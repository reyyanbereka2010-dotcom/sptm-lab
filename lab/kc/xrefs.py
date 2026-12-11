#!/usr/bin/env python3
"""Find fixup refs and adrp+add refs to a target VA."""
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

def fo_of(va):
    for f0, f1, sva, kn, sn in regs:
        if sva <= va < sva + (f1 - f0):
            return f0 + (va - sva), kn, sn
    return None, None, None

def refs_fixup(target):
    want = (target - B) & 0xffffffff
    out = []
    n = len(data) // 8
    for i in range(n):
        w = struct.unpack_from('<Q', data, i * 8)[0]
        if (w & 0xffffffff) == want and (w >> 63):
            va, kn, sn = va_of(i * 8)
            out.append((va, kn, sn, w))
    return out

def refs_abs64(target):
    out = []
    pat = struct.pack('<Q', target)
    i = data.find(pat)
    while i != -1:
        va, kn, sn = va_of(i)
        out.append((va, kn, sn))
        i = data.find(pat, i + 1)
    return out

def refs_adrp_add(target):
    # find adrp targeting page, then an add within next 8 instrs producing target
    out = []
    words = struct.unpack_from(f'<{len(data)//4}I', data, 0)
    n = len(words)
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
        # scan next 8 instrs for add with imm matching target-page (only low 12 bits)
        for j in range(1, 9):
            if i + j >= n:
                break
            w2 = words[i + j]
            # ADD (immediate) 64-bit: sf=1 op=0 S=0 100010 sh imm12 Rn Rd
            if (w2 & 0x7F000000) == 0x11000000:
                sh = (w2 >> 22) & 1
                imm12 = (w2 >> 10) & 0xfff
                off = imm12 << (12 if sh else 0)
                if page + off == target:
                    out.append((pc, kn, sn, j))
                    break
            # ADD shifted reg 64: 10001011 shift 0 imm6 Rm Rn Rd
            if (w2 & 0xFF200000) == 0x8B000000 and ((w2 >> 22) & 3) == 0:
                pass
    return out

target = int(sys.argv[1], 0)
print(f'== target {target:#x} ==')
print('fixup refs (base %#x):' % B)
for va, kn, sn, w in refs_fixup(target):
    print(f'   word va {va:#x}  {kn}/{sn}  raw={w:#018x}')
print('abs64 refs:')
for va, kn, sn in refs_abs64(target):
    print(f'   {va:#x}  {kn}/{sn}')
print('adrp+add refs:')
for pc, kn, sn, j in refs_adrp_add(target):
    print(f'   adrp at {pc:#x} (+{j} insns) {kn}/{sn}')
