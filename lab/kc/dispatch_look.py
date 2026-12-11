#!/usr/bin/env python3
"""Find AGX-code sites that (a) materialise an AGX __const address via adrp(+add)
and then (b) perform a register-offset load `ldr Xt,[Xn,Xm{,lsl#3}]` using that
register as base -- the hallmark of a table/selector dispatch."""
import sys, struct
sys.path.insert(0, '/path/to/sptm-lab/lab')
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kext_callers import kext_regions

B = 0xfffffff007004000
data = open('kernel-24A446.decompressed', 'rb').read()
regs = kext_regions(data)
kext = sys.argv[1] if len(sys.argv) > 1 else 'com.apple.AGXG14P'

# const ranges
constr = [(r[2], r[2] + (r[1] - r[0])) for r in regs
          if r[3] == kext and r[4] in ('__const', '__DATA_CONST', '__data')]
textr = [(r[2], r[2] + (r[1] - r[0]), r[0]) for r in regs
         if r[3] == kext and r[4].endswith('__text')]
if not textr:
    textr = [(r[2], r[2] + (r[1] - r[0]), r[0]) for r in regs if r[3] == kext]

def va2fo(va):
    for r in regs:
        sva = r[2]; f0 = r[0]; f1 = r[1]
        if sva <= va < sva + (f1 - f0):
            return f0 + (va - sva)
    return None

def in_const(v):
    return any(lo <= v < hi for lo, hi in constr)

def is_text(v):
    return any(lo <= v < hi for lo, hi, _ in textr)

def add_imm(w2):
    if (w2 & 0x7F000000) in (0x11000000, 0x51000000):
        sh = (w2 >> 22) & 1
        off = ((w2 >> 10) & 0xfff) << (12 if sh else 0)
        sub = (w2 & 0x7F000000) == 0x51000000
        return off, sub
    return None

def dis(w):
    # return (mnem, Rt, Rn, Rm) for register-offset ldr
    if (w & 0xFFE00C00) == 0xF8600800:
        return ('ldr-reg', w & 0x1f, (w >> 5) & 0x1f, (w >> 16) & 0x1f)
    return None

hits = []
for lo, hi, fo_base in textr:
    n = (hi - lo) // 4
    words = struct.unpack_from(f'<{n}I', data, fo_base)
    i = 0
    while i < n:
        w = words[i]
        pc = lo + i * 4
        if (w & 0x9F000000) == 0x90000000:
            immlo = (w >> 29) & 3
            immhi = (w >> 5) & 0x7ffff
            imm = (immhi << 2) | immlo
            if imm & (1 << 20): imm -= 1 << 21
            page = (pc & ~0xfff) + (imm << 12)
            rd = w & 0x1f
            cur = page
            last = None
            j = i + 1
            while j < n and j < i + 4:
                r = add_imm(words[j])
                if r is None or (words[j] & 0x1f) != rd:
                    break
                off, sub = r
                cur = cur - off if sub else cur + off
                last = j
                j += 1
            if last is not None and in_const(cur):
                # scan next 14 insns for reg-offset ldr with base == rd
                for k in range(last + 1, min(n, last + 15)):
                    d = dis(words[k])
                    if d and d[2] == rd:
                        hits.append((pc, cur, lo + k * 4, words[k]))
                        break
            i = last + 1 if last is not None else i + 1
        else:
            i += 1

print(f'{kext}: {len(hits)} adrp(const)+reg-offset-load sites')
for pc, base, at, w in hits:
    Rt = w & 0x1f; Rm = (w >> 16) & 0x1f; S = (w >> 12) & 1
    print(f'  adrp {pc:#x} -> const {base:#x} ; load at {at:#x}  ldr x{Rt},[x{(w>>5)&0x1f},x{Rm}{",lsl#3" if S else ""}]')
