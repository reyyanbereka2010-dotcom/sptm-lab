#!/usr/bin/env python3
"""Dump a vtable (chained fixups, hi32=meta, lo32=offset) with names."""
import sys, json, bisect
sys.path.insert(0, '/path/to/sptm-lab/lab')
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kcfileset import load_kernel

data, ks = load_kernel('/path/to/sptm-lab/lab/kc/kernel-24A446.decompressed')
kk = [v for n, v in ks.items() if 'AppleSEPKeyStore' in n][0]
BASE = 0xfffffff007004000

syms = sorted((int(a), n) for a, n in json.load(
    open('/path/to/sptm-resources/lab/kc/kernel-24A446.decompressed.symbols.json')).items())
saddrs = [a for a, _ in syms]

def near(a):
    j = bisect.bisect_right(saddrs, a) - 1
    if j < 0:
        return ''
    d = a - syms[j][0]
    return f'{syms[j][1]}+{d:#x}' if d <= 0x200000 else ''

def fo_of(va):
    # core kernel region: file offset == va - BASE for the main __TEXT? use segments
    from dis_va import build_segments, va2fo
    segl = build_segments(data)
    return va2fo(segl, va)[0]

vt = int(sys.argv[1], 0)
n = int(sys.argv[2]) if len(sys.argv) > 2 else 64
fo = fo_of(vt)
print(f'vtable {vt:#x} fo {fo:#x} name={near(vt)}')
import struct
for i in range(n):
    w = struct.unpack_from('<Q', data, fo + i * 8)[0]
    t = BASE + (w & 0xffffffff)
    auth = (w >> 63) & 1
    div = (w >> 48) & 0x7fff
    print(f'  slot {i:3d} (+{i*8:#4x}): {t:#x} auth={auth} div={div:#x} {near(t)}')
