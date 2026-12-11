#!/usr/bin/env python3
"""Resolve the chained-fixup decoder base for the kernelcache."""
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

def fo_of(va):
    for f0, f1, sva, kn, sn in regs:
        if sva <= va < sva + (f1 - f0):
            return f0 + (va - sva), kn, sn
    return None, None, None

def u32(fo): return struct.unpack_from('<I', data, fo)[0]
BTI = 0xd503245f
def isfn(va):
    fo, kn, sn = fo_of(va)
    if fo is None: return False, None, None
    return (u32(fo) == BTI), kn, sn

print('== IOGPU reference words ==')
for fo in (0xff4ca0, 0xff51e0):
    va, kn, sn = va_of(fo)
    w = struct.unpack_from('<Q', data, fo)[0]
    low = w & 0xffffffff
    hi = w >> 32
    print(f'fo={fo:#x} va={va:#x} {kn}/{sn} word={w:#018x} low32={low:#x} hi32={hi:#010x} auth={w>>63}')
    for B in (0xfffffff007000000, 0xfffffff007004000):
        t = B + low
        ok, kn2, sn2 = isfn(t)
        print(f'    base {B:#x} -> target {t:#x}  bti_c={ok}  {kn2}/{sn2}')

print()
print('== candidate bti check ==')
for va in (0xfffffff009969348, 0xfffffff00996f348, 0xfffffff0082014fc, 0xfffffff0081fd4fc,
           0xfffffff0082014f0, 0xfffffff0081fd4f0, 0xfffffff008201794, 0xfffffff0081fd794):
    ok, kn, sn = isfn(va)
    print(f'{va:#x}  bti_c={ok}  {kn}/{sn}')
