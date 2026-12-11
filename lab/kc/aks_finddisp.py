import sys, struct
sys.path.insert(0, '/path/to/sptm-lab/lab')
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kext_callers import kext_regions, va_of

path = sys.argv[1] if len(sys.argv) > 1 else '/path/to/sptm-lab/lab/kc/kernel-24A446.decompressed'
data = open(path, 'rb').read()
regs = kext_regions(data)
BASE = 0xfffffff007004000
target = 0xfffffff00916c778

# 1) data pointers (chained fixup): BASE + low32 == target
print('=== data/section pointers (BASE+low32) ===')
for f0, f1, va, kn, sn in regs:
    if sn.endswith('__text'):
        continue
    n = (f1 - f0) // 8
    w = struct.unpack_from('<%dQ' % n, data, f0)
    for i in range(n):
        if (w[i] & 0xffffffff) == (target - BASE) & 0xffffffff:
            print(f'  {kn} {sn} @ {va + i*8:#x} (word {w[i]:#018x})')

# 2) bl callers
print('=== bl/b callers ===')
n = len(data) // 4
words = struct.unpack_from('<%dI' % n, data, 0)
for i in range(n):
    wp = words[i]
    op = wp & 0xFC000000
    if op not in (0x94000000, 0x14000000):
        continue
    off = wp & 0x03FFFFFF
    if off & 0x02000000:
        off -= 0x04000000
    pc = i * 4
    pva, _, _ = va_of(regs, pc)
    if pva is None:
        continue
    if pva + (off << 2) == target:
        print(f'  call at {pva:#x} ({va_of(regs,pc)[1]})')

# 3) wide vtable scan
print('=== vtable scan 0..300 ===')
vt_va = 0xfffffff007ed2a58
vtfo = None
for f0, f1, va, kn, sn in regs:
    if va <= vt_va < va + (f1 - f0):
        vtfo = f0 + (vt_va - va)
        break
for i in range(0, 300):
    w = struct.unpack_from('<Q', data, vtfo + i * 8)[0]
    t = BASE + (w & 0xffffffff)
    if t == target:
        print(f'  *** slot {i} (byte {i*8:#x})')
