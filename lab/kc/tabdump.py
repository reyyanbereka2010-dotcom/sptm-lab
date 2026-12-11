#!/usr/bin/env python3
"""Dump a table of chained-fixup pointers and decode each to a target VA."""
import sys, struct
sys.path.insert(0, '/path/to/sptm-lab/lab')
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kext_callers import kext_regions

KC = 0xfffffff007004000
path = 'kernel-24A446.decompressed'
data = open(path, 'rb').read()
regs = kext_regions(data)

def fo_of(va):
    for f0, f1, sva, kn, sn in regs:
        if sva <= va < sva + (f1 - f0):
            return f0 + (va - sva), kn, sn
    return None, None, None

def va_of(fo):
    for f0, f1, sva, kn, sn in regs:
        if f0 <= fo < f1:
            return sva + (fo - f0), kn, sn
    return None, None, None

def decode(word):
    auth = word >> 63
    low = word & 0xFFFFFFFF
    hi = (word >> 32) & 0xFFFFFFFF
    if auth:
        div = hi & 0xFFFF
        addrdiv = (hi >> 16) & 1
        key = (hi >> 17) & 3
        nxt = (hi >> 19) & 0x7FF
        bind = (hi >> 30) & 1
        tgt = KC + low
        kind = f'AUTH rebase tgt={tgt:#x} div={div:#x} addrdiv={addrdiv} key={key} next={nxt} bind={bind}'
    else:
        high8 = (hi >> 11) & 0xFF
        nxt = (hi >> 19) & 0x7FF
        bind = (hi >> 30) & 1
        tgt = ((high8 << 56) | KC) + low
        kind = f'plain tgt={tgt:#x} high8={high8:#x} next={nxt} bind={bind}'
    return tgt, kind

start = int(sys.argv[1], 0)
count = int(sys.argv[2]) if len(sys.argv) > 2 else 32
stride = int(sys.argv[3]) if len(sys.argv) > 3 else 8
fo, kn, sn = fo_of(start)
print(f'# dump {start:#x} fo={fo:#x} {kn}/{sn} count={count} stride={stride}')
for i in range(count):
    off = fo + i * stride
    w = struct.unpack_from('<Q', data, off)[0]
    rva, _, _ = va_of(off)
    tgt, kind = decode(w)
    mark = ''
    tv, tk, ts = va_of(tgt)
    if tv is not None:
        mark = f'  -> {tk}/{ts}'
    print(f'[{i:3d}] {rva:#x}: {w:#018x}  {kind}{mark}')
