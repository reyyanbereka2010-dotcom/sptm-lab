#!/usr/bin/env python3
"""Scan a kext's pointer sections for IOExternalMethodDispatch-style tables.
Entry = 24 bytes: {fixup fn ptr, u32 checkIn, u32 structInSize, u32 checkOut, u32 structOutSize}.
A run of >=3 consecutive entries whose first qword decodes to a __text function
is a candidate dispatch table."""
import sys, struct
sys.path.insert(0, '/path/to/sptm-lab/lab')
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kext_callers import kext_regions

B = 0xfffffff007004000
data = open('kernel-24A446.decompressed', 'rb').read()
regs = kext_regions(data)
kext = sys.argv[1] if len(sys.argv) > 1 else 'com.apple.AGXG14P'
STRIDE = int(sys.argv[2], 0) if len(sys.argv) > 2 else 0x18

def va_of(fo):
    for f0, f1, sva, kn, sn in regs:
        if f0 <= fo < f1:
            return sva + (fo - f0), kn, sn
    return None, None, None

def is_text(va):
    for f0, f1, sva, kn, sn in regs:
        if kn == kext and sn == '__text' and sva <= va < sva + (f1 - f0):
            return True
    return False

secs = [r for r in regs if r[3] == kext and r[4] in
        ('__const', '__DATA_CONST', '__data')]

def dec(fo):
    w = struct.unpack_from('<Q', data, fo)[0]
    if not (w >> 63):
        return None
    return B + (w & 0xffffffff)

runs = []
for f0, f1, sva, kn, sn in secs:
    n = (f1 - f0) // STRIDE
    run_start = None
    for i in range(n):
        fo = f0 + i * STRIDE
        t = dec(fo)
        ok = t is not None and is_text(t)
        if ok:
            if run_start is None:
                run_start = i
        else:
            if run_start is not None and (i - run_start) >= 3:
                runs.append((f0 + run_start * STRIDE, i - run_start, sn))
            run_start = None
    if run_start is not None and (n - run_start) >= 3:
        runs.append((f0 + run_start * STRIDE, n - run_start, sn))

print(f'{kext}: {len(runs)} candidate stride-{STRIDE:#x} tables')
for startfo, cnt, sn in runs:
    sva, _, _ = va_of(startfo)
    print(f'\n  table va {sva:#x}  entries={cnt}  ({sn})')
    for j in range(cnt):
        w = struct.unpack_from('<Q', data, startfo + j * STRIDE)[0]
        t = B + (w & 0xffffffff)
        flds = struct.unpack_from('<4I', data, startfo + j * STRIDE + 8)
        print(f'    [{j:2d}] fn={t:#x}  in={flds[0]} structIn={flds[1]} out={flds[2]} structOut={flds[3]}')
