#!/usr/bin/env python3
"""Strict IOExternalMethodDispatch scanner.
Modern form (stride 0x18): {q fn(rebase->text); u32 a,b,c,d}  all a..d <= 0x100000, >=1 nonzero.
Old form   (stride 0x20): {q obj(rebase|null); q fn(rebase->text); u32 a,b,c,d}
Require >=4 consecutive entries."""
import sys, struct
sys.path.insert(0, '/path/to/sptm-lab/lab')
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kext_callers import kext_regions

B = 0xfffffff007004000
data = open('kernel-24A446.decompressed', 'rb').read()
regs = kext_regions(data)
kext = sys.argv[1] if len(sys.argv) > 1 else 'com.apple.AGXG14P'
MAXC = int(sys.argv[2], 0) if len(sys.argv) > 2 else 0x100000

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

secs = [r for r in regs if r[3] == kext and r[4] in ('__const', '__DATA_CONST', '__data')]

def reb(fo):
    w = struct.unpack_from('<Q', data, fo)[0]
    if not (w >> 63):
        return None
    return B + (w & 0xffffffff)

def entry_ok(fo, stride):
    if stride == 0x18:
        t = reb(fo)
        if t is None or not is_text(t):
            return False
        a, b, c, d = struct.unpack_from('<4I', data, fo + 8)
    else:
        o = reb(fo)
        # obj may be null-rebase (points to B) meaning NULL sentinel
        t = reb(fo + 8)
        if t is None or not is_text(t):
            return False
        a, b, c, d = struct.unpack_from('<4I', data, fo + 16)
    for x in (a, b, c, d):
        if x > MAXC:
            return False
    if a == b == c == d == 0:
        # allow at most one fully-zero entry (terminator), handled by caller
        pass
    return True

for stride in (0x18, 0x20):
    print(f'--- stride {stride:#x} ---')
    for f0, f1, sva, kn, sn in secs:
        n = (f1 - f0) // stride
        i = 0
        while i < n:
            if entry_ok(f0 + i * stride, stride):
                j = i
                while j < n and entry_ok(f0 + j * stride, stride):
                    j += 1
                # count nonzero entries
                nz = 0
                for k in range(i, j):
                    if stride == 0x18:
                        a, b, c, d = struct.unpack_from('<4I', data, f0 + k * stride + 8)
                    else:
                        a, b, c, d = struct.unpack_from('<4I', data, f0 + k * stride + 16)
                    if a or b or c or d:
                        nz += 1
                if (j - i) >= 4 and nz >= 3:
                    tva = sva + (f0 + i * stride - f0) if False else None
                    print(f'  table @ {sva + i*stride:#x}  entries={j-i} nz={nz}  ({sn})')
                    for k in range(i, min(j, i + 12)):
                        fo = f0 + k * stride
                        if stride == 0x18:
                            fn = B + (struct.unpack_from('<Q', data, fo)[0] & 0xffffffff)
                            a, b, c, d = struct.unpack_from('<4I', data, fo + 8)
                        else:
                            fn = B + (struct.unpack_from('<Q', data, fo + 8)[0] & 0xffffffff)
                            a, b, c, d = struct.unpack_from('<4I', data, fo + 16)
                        print(f'     [{k-i:2d}] fn={fn:#x} a={a:#x} b={b:#x} c={c:#x} d={d:#x}')
                i = j
            else:
                i += 1
