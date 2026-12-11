#!/usr/bin/env python3
"""List every adrp+1..3add site whose final VA falls in [lo,hi). Cross-references
table-installation sites to vtable regions.

Usage: adrp_land.py <text-lo> <text-hi> <land-lo> <land-hi>
"""
import sys, struct, collections
sys.path.insert(0, '/path/to/sptm-lab/lab')
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')

B = 0xfffffff007004000
data = open('kernel-24A446.decompressed', 'rb').read()
tlo, thi, llo, lhi = (int(x, 0) for x in sys.argv[1:5])
n = (thi - tlo) // 4
words = struct.unpack_from(f'<{n}I', data, tlo - B)

def add_imm(w):
    if (w & 0x7F000000) == 0x11000000:
        sh = (w >> 22) & 1
        return (((w >> 10) & 0xfff) << (12 if sh else 0)), (w >> 5) & 0x1f, w & 0x1f
    return None

res = collections.Counter()
for i in range(n - 4):
    w = words[i]
    if (w & 0x9F000000) != 0x90000000:
        continue
    immlo = (w >> 29) & 3
    immhi = (w >> 5) & 0x7ffff
    imm = (immhi << 2) | immlo
    if imm & (1 << 20):
        imm -= 1 << 21
    pc = tlo + i * 4
    page = (pc & ~0xfff) + (imm << 12)
    cur = page
    reg = w & 0x1f
    for j in range(1, 4):
        a = add_imm(words[i + j])
        if not a:
            break
        off, rn2, rd = a
        if rn2 != reg:
            break
        cur += off
        reg = rd
        if llo <= cur < lhi:
            res[cur] += 1
            print(f'  site {pc:#x}  -> {cur:#x}  (adds={j})')

print(f'# {len(res)} distinct landing VAs in [{llo:#x},{lhi:#x})')
