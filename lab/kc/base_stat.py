#!/usr/bin/env python3
"""Decide the chained-fixup decoder base by the rate at which decoded
targets land on real function starts (bti c) inside __text."""
import sys, struct
sys.path.insert(0, '/path/to/sptm-lab/lab')
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kext_callers import kext_regions

data = open('kernel-24A446.decompressed', 'rb').read()
regs = kext_regions(data)
BTI = 0xd503245f
BASES = (0xfffffff007000000, 0xfffffff007004000)

# pointer sections for a kext (not code, not cstring/oslog)
def ptr_sections(kn0):
    return [r for r in regs if r[3] == kn0 and r[4] in
            ('__const', '__DATA_CONST', '__got', '__auth_got', '__data',
             '__kalloc_type', '__kalloc_var', '__mod_init_func', '__mod_term_func')]

def text_ranges(kn0):
    return [(va, va + (f1 - f0)) for f0, f1, va, kn, sn in regs
            if kn == kn0 and sn in ('__text', '__auth_stubs')]

for kext in ('com.apple.AGXG14P', 'com.apple.iokit.IOGPUFamily',
             'com.apple.driver.AppleM2ScalerCSCDriver'):
    texts = text_ranges(kext)
    def in_text(t):
        for a, b in texts:
            if a <= t < b:
                return True
        return False
    stats = {B: [0, 0, 0] for B in BASES}   # [auth fixups, targets in text, targets on bti]
    total = 0
    for f0, f1, sva, kn, sn in ptr_sections(kext):
        n = (f1 - f0) // 8
        for i in range(n):
            w = struct.unpack_from('<Q', data, f0 + i * 8)[0]
            if not (w >> 63):
                continue
            low = w & 0xffffffff
            if low == 0:
                continue
            total += 1
            for B in BASES:
                t = B + low
                stats[B][0] += 1
                if in_text(t):
                    stats[B][1] += 1
                    fo = None
                    for g0, g1, gva, gkn, gsn in regs:
                        if gva <= t < gva + (g1 - g0):
                            fo = g0 + (t - gva); break
                    if fo is not None and struct.unpack_from('<I', data, fo)[0] == BTI:
                        stats[B][2] += 1
    print(f'\n### {kext}   auth-rebase fixup words: {total}')
    for B in BASES:
        a, it, bt = stats[B]
        print(f'  base {B:#x}: in-__text={it} ({100*it/a:.1f}%)  on-bti_c={bt} ({100*bt/a:.1f}%)')
