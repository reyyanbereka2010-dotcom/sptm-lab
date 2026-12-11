import sys, struct
sys.path.insert(0, '/path/to/sptm-lab/lab')
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kext_callers import kext_regions, va_of

path = sys.argv[1] if len(sys.argv) > 1 else '/path/to/sptm-lab/lab/kc/kernel-24A446.decompressed'
data = open(path, 'rb').read()
regs = kext_regions(data)
BASE = 0xfffffff007004000

lo, hi = (int(sys.argv[2], 0), int(sys.argv[3], 0)) if len(sys.argv) > 3 else (0xfffffff00916c000, 0xfffffff00916d000)

# scan EVERY word in the file for chained-fixup pointer into [lo,hi)
n = len(data) // 8
w = struct.unpack_from('<%dQ' % n, data, 0)
found = []
for i in range(n):
    t = BASE + (w[i] & 0xffffffff)
    if lo <= t < hi:
        va, kn, sn = va_of(regs, i * 8)
        found.append((i * 8, va, kn, sn, t))
print(f'pointers into [{lo:#x},{hi:#x}): {len(found)}')
for fo, va, kn, sn, t in found:
    print(f'  loc fo={fo:#x} {va and hex(va)} {kn}/{sn}  -> {t:#x}')
