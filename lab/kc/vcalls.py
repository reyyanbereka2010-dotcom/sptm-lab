#!/usr/bin/env python3
"""Find virtual-call sites: `ldr xN,[xM,#imm]` followed (within a few insns) by a
register-indirect branch using xN. Reports site VA, imm (the vtable slot offset)
and the callee register. Used to locate callers of a precise vtable slot.

Usage: vcalls.py <lo-va> <hi-va> [imm-filter-hex]
"""
import sys, struct
sys.path.insert(0, '/path/to/sptm-lab/lab')
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kext_callers import kext_regions

B = 0xfffffff007004000
data = open('kernel-24A446.decompressed', 'rb').read()
lo = int(sys.argv[1], 0); hi = int(sys.argv[2], 0)
filt = int(sys.argv[3], 0) if len(sys.argv) > 3 else None
n = (hi - lo) // 4
words = struct.unpack_from(f'<{n}I', data, lo - B)

def ldr_imm(w):
    # LDR (immediate, unsigned offset), 64-bit: 1111 1001 01 imm12 Rn Rt
    if (w & 0xFFC00000) == 0xF9400000:
        return ((w >> 10) & 0xfff) * 8, (w >> 5) & 0x1f, w & 0x1f
    # LDR (immediate, pre-index), 64-bit: 1111 1000 01 imm9 11 Rn Rt
    if (w & 0xFFE00C00) == 0xF8400C00:
        imm = (w >> 12) & 0x1ff
        if imm & 0x100: imm -= 0x200
        return imm * 8, (w >> 5) & 0x1f, w & 0x1f
    # LDR (immediate, post-index), 64-bit: 1111 1000 01 imm9 01 Rn Rt
    if (w & 0xFFE00C00) == 0xF8400400:
        imm = (w >> 12) & 0x1ff
        if imm & 0x100: imm -= 0x200
        return imm * 8, (w >> 5) & 0x1f, w & 0x1f
    return None

def branch_reg(w):
    # BLR xN / BR xN  (unauthenticated register branch)
    if (w & 0xFFFFFC1F) == 0xD63F0000:
        return (w >> 5) & 0x1f
    if (w & 0xFFFFFC1F) == 0xD61F0000:
        return (w >> 5) & 0x1f
    # Pointer-authenticated register branches (BRAA/BLRAA/BRAB/BLRAB/BLRAAZ/...):
    # all live in the 0xD6000000 / 0xD7000000 space and encode the target in Rn.
    if (w & 0xFE000000) == 0xD6000000:
        return (w >> 5) & 0x1f
    return None

hits = []
for i in range(n):
    d = ldr_imm(words[i])
    if not d:
        continue
    imm, rn, rt = d
    if filt is not None and imm != filt:
        continue
    for j in range(1, 12):
        if i + j >= n: break
        br = branch_reg(words[i + j])
        if br == rt:
            hits.append((lo + i * 4, imm, rn, rt, lo + (i + j) * 4))
            break

print(f'sites in [{lo:#x},{hi:#x}) imm={filt if filt is None else hex(filt)}: {len(hits)}')
for s, imm, rn, rt, b in hits[:200]:
    print(f'  {s:#x}  ldr x{rt},[x{rn},{imm:#x}]   br x{rt} @ {b:#x}')
