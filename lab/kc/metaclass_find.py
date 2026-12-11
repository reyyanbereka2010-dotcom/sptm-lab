#!/usr/bin/env python3
"""Find IOKit MetaClass vtables and their alloc slot (slot 13), then match a
given alloc VA to the class. MetaClass vtables start 2 class-specific slots
then shared OSMetaClass base slots."""
import sys, struct
sys.path.insert(0, '/path/to/sptm-lab/lab')
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kext_callers import kext_regions

B = 0xfffffff007004000
data = open('kernel-24A446.decompressed', 'rb').read()
regs = kext_regions(data)
kext = 'com.apple.AGXG14P'

def va_of(fo):
    for f0, f1, sva, kn, sn in regs:
        if f0 <= fo < f1:
            return sva + (fo - f0), kn, sn
    return None, None, None

# shared OSMetaClass base slot values (low32) as seen in MetaClass vtables
SHARED_LOW = {0x38b0d28, 0x38b7fa8, 0x3a7cba8, 0x38b0d1c, 0x38b0d14, 0x38b0d0c}

secs = [r for r in regs if r[3] == kext and r[4] in ('__const', '__DATA_CONST')]

def word(fo):
    return struct.unpack_from('<Q', data, fo)[0]

want_alloc = int(sys.argv[1], 0) if len(sys.argv) > 1 else 0xfffffff008201860
found = []
for f0, f1, sva, kn, sn in secs:
    n = (f1 - f0) // 8
    for i in range(n):
        w2 = word(f0 + (i + 2) * 8) if i + 2 < n else 0
        if (w2 & 0xffffffff) in SHARED_LOW and (w2 >> 63):
            base = f0 + i * 8
            alloc = word(base + 13 * 8)
            if (alloc >> 63):
                t = B + (alloc & 0xffffffff)
                bva, _, _ = va_of(base)
                ava = t
                found.append((bva, ava))
                if ava == want_alloc:
                    print(f'*** MATCH: MetaClass vtable {bva:#x} alloc {ava:#x}')

print(f'total MetaClass vtables found: {len(found)}')
# print a few
for bva, ava in found[:8]:
    print(f'  {bva:#x} alloc {ava:#x}')
