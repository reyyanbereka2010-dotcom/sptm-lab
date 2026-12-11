#!/usr/bin/env python3
"""Callers of 0x9175108 and 0x91949c0 (from-anywhere scan)."""
import sys, bisect, struct
sys.path.insert(0, '/path/to/sptm-lab/lab')
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kcfileset import load_kernel
from funcstarts import decode as fs_decode

data, ks = load_kernel('/path/to/sptm-lab/lab/kc/kernel-24A446.decompressed')
kk = [v for n, v in ks.items() if 'AppleSEPKeyStore' in n][0]
sec = {sn: (a, s, fo) for seg, sn, a, s, fo in kk.sections}
t0, tsz, tfo = sec['__text']
nm, text_base, starts = fs_decode(data, 'com.apple.driver.AppleSEPKeyStore')
starts = sorted(starts)

def fn_of(a):
    j = bisect.bisect_right(starts, a) - 1
    return starts[j]

def callers(target):
    out = []
    for off in range(tfo, tfo + tsz, 4):
        w = struct.unpack_from('<I', data, off)[0]
        op = w & 0xfc000000
        if op in (0x94000000, 0x14000000):
            imm = w & 0x03ffffff
            if imm & 0x02000000:
                imm -= 0x04000000
            pc = t0 + (off - tfo)
            if pc + (imm << 2) == target:
                out.append((pc, 'bl' if op == 0x94000000 else 'b'))
    return out

for name, tgt in [('0x9175108', 0xfffffff009175108), ('0x91949c0', 0xfffffff0091949c0)]:
    cs = callers(tgt)
    print(f'-- {name}: {len(cs)} callers')
    for pc, kind in cs:
        print(f'   {pc:#x} {kind} in fn {fn_of(pc):#x}')
