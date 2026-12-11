#!/usr/bin/env python3
"""Find every chained-fixup pointer word whose decoded target lies in a VA range.
Decoder base (empirically proven, 100% bti-c hit rate): 0xfffffff007004000.
Reports the containing table and its neighbouring entries."""
import sys, struct
sys.path.insert(0, '/path/to/sptm-lab/lab')
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kext_callers import kext_regions

B = 0xfffffff007004000
data = open('kernel-24A446.decompressed', 'rb').read()
regs = kext_regions(data)
BTI = 0xd503245f

def va_of(fo):
    for f0, f1, sva, kn, sn in regs:
        if f0 <= fo < f1:
            return sva + (fo - f0), kn, sn
    return None, None, None

def in_code(va):
    for f0, f1, sva, kn, sn in regs:
        if sn in ('__text',) and sva <= va < sva + (f1 - f0):
            return True
    return False

t0 = int(sys.argv[1], 0) if len(sys.argv) > 1 else 0xfffffff008201400
t1 = int(sys.argv[2], 0) if len(sys.argv) > 2 else 0xfffffff008201900
ctx = int(sys.argv[3]) if len(sys.argv) > 3 else 6   # context entries around each hit

hits = []
n = len(data) // 8
w64 = struct.unpack_from(f'<{n}Q', data, 0)
for i in range(n):
    w = w64[i]
    if not (w >> 63):
        continue
    low = w & 0xffffffff
    t = B + low
    if t0 <= t < t1:
        hits.append((i * 8, t, w))
print(f'fixup refs into [{t0:#x},{t1:#x}): {len(hits)}')
for fo, t, w in hits:
    va, kn, sn = va_of(fo)
    isfn = in_code(t)
    # locate table start: walk back while previous words decode to code starts
    print(f'\n  target {t:#x}  (is_func_start={in_code(t)})')
    print(f'  word at fo {fo:#x} va {va:#x}  {kn}/{sn}  raw={w:#018x} low32={w&0xffffffff:#x} hi32={w>>32:#010x}')
    for j in range(-ctx, ctx + 1):
        f2 = fo + j * 8
        if f2 < 0: continue
        w2 = struct.unpack_from('<Q', data, f2)[0]
        v2, k2, s2 = va_of(f2)
        if w2 >> 63:
            t2 = B + (w2 & 0xffffffff)
            fnt = in_code(t2)
            tag = '<-- HIT' if j == 0 else (f'code_start={fnt}' if fnt else 'data')
            print(f'      [{j:+d}] {v2:#x} tgt={t2:#x} {tag}')
        else:
            print(f'      [{j:+d}] {v2:#x} raw={w2:#018x} (not fixup)')
