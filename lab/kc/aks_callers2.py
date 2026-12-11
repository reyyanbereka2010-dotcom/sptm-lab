#!/usr/bin/env python3
"""List ALL callers of blob/out helpers and enclosing fns; callers of 0x192e80
and of the fn containing 0x194a14."""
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

for name, tgt in [('blob 0x915c5a8', 0xfffffff00915c5a8),
                  ('out  0x915c8b8', 0xfffffff00915c8b8),
                  ('fn   0x192e80', 0xfffffff009192e80),
                  ('fn   0x194a00-region', None)]:
    if tgt is None:
        continue
    cs = callers(tgt)
    print(f'-- {name}: {len(cs)} callers')
    seen = {}
    for pc, kind in cs:
        seen.setdefault(fn_of(pc), []).append((pc, kind))
    for f, lst in sorted(seen.items()):
        print(f'   {f:#x} x{len(lst)}: {[hex(p) for p, k in lst[:6]]}')
print('fn containing 0x194a14:', hex(fn_of(0xfffffff009194a14)))
