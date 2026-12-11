#!/usr/bin/env python3
"""Find maximal runs of consecutive 8-byte chained-fixup words (bit63 set) whose
targets land in a given kext's __text. Prints run start VA, length, target span.
These runs are function-pointer tables (vtables / dispatch tables)."""
import sys, struct
sys.path.insert(0, '/path/to/sptm-lab/lab')
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kext_callers import kext_regions

B = 0xfffffff007004000
data = open('kernel-24A446.decompressed', 'rb').read()
regs = kext_regions(data)
kext = sys.argv[1] if len(sys.argv) > 1 else 'com.apple.AGXG14P'
MINRUN = int(sys.argv[2]) if len(sys.argv) > 2 else 10

def va_of(fo):
    for f0, f1, sva, kn, sn in regs:
        if f0 <= fo < f1:
            return sva + (fo - f0), kn, sn
    return None, None, None

tsegs = [(r[0], r[1], r[2], r[4]) for r in regs if r[3] == kext]
sections = [r for r in regs if r[3] == kext and r[4] in ('__const', '__DATA_CONST', '__data')]

def in_text(va):
    for f0, f1, sva, sn in tsegs:
        if sn == '__text' and sva <= va < sva + (f1 - f0):
            return True
    return False

for f0, f1, sva, kn, sn in sections:
    n = (f1 - f0) // 8
    words = struct.unpack_from(f'<{n}Q', data, f0)
    i = 0
    while i < n:
        w = words[i]
        t = B + (w & 0xffffffff) if (w >> 63) else None
        if t is not None and in_text(t):
            j = i
            tgts = []
            while j < n:
                w2 = words[j]
                if not (w2 >> 63):
                    break
                t2 = B + (w2 & 0xffffffff)
                if not in_text(t2):
                    break
                tgts.append(t2)
                j += 1
            if (j - i) >= MINRUN:
                print(f'{sn} run @ {sva + i*8:#x}  len={j-i}')
                print(f'    targets {min(tgts):#x}..{max(tgts):#x}')
            i = j
        else:
            i += 1
