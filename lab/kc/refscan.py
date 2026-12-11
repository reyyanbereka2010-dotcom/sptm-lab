#!/usr/bin/env python3
"""Exhaustive branch/ADR P reference scan for a target VA in the kernelcache."""
import sys, struct
import numpy as np
sys.path.insert(0, '/path/to/sptm-lab/lab')
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kext_callers import kext_regions

KC = 0xfffffff007000000  # fixup decode base

TARGET = int(sys.argv[1], 0) if len(sys.argv) > 1 else 0xfffffff0082014fc
path = sys.argv[2] if len(sys.argv) > 2 else 'kernel-24A446.decompressed'
data = open(path, 'rb').read()
regs = kext_regions(data)

# Build fo -> (va, kext, sect)
bounds = []
for f0, f1, va, kn, sn in regs:
    bounds.append((f0, f1, va, kn, sn))
bounds.sort()

def va_of(fo):
    lo, hi = 0, len(bounds) - 1
    while lo <= hi:
        m = (lo + hi) // 2
        f0, f1, va, kn, sn = bounds[m]
        if fo < f0: hi = m - 1
        elif fo >= f1: lo = m + 1
        else: return va + (fo - f0), kn, sn
    return None, None, None

words = np.frombuffer(data[: len(data) // 4 * 4], dtype='<u4')
n = words.size
print(f'image words: {n}')

def sext(v, bits):
    m = 1 << (bits - 1)
    return (v ^ m) - m

# masks
def scan_branch(opmask, opval, immbits, immpos, kind):
    sel = (words & np.uint32(opmask)) == np.uint32(opval)
    idx = np.nonzero(sel)[0]
    imm = (words[idx] >> np.uint32(immpos)) & np.uint32((1 << immbits) - 1)
    imm = imm.astype(np.int64)
    imm = np.where(imm & (1 << (immbits - 1)), imm - (1 << immbits), imm)
    offs = (imm << 2).tolist()
    hits = []
    for i, d in zip(idx.tolist(), offs):
        pc, kn, sn = va_of(i * 4)
        if pc is None: continue
        t = pc + d
        if t == TARGET:
            hits.append((pc, kn, sn, kind))
    return hits

hits = []
# b / bl  (imm26, <<2)
hits += scan_branch(0xFC000000, 0x14000000, 26, 0, 'b')
hits += scan_branch(0xFC000000, 0x94000000, 26, 0, 'bl')
# b.cond (imm19)
hits += scan_branch(0xFF000010, 0x54000000, 19, 5, 'b.cond')
# cbz/cbnz (imm19)
hits += scan_branch(0x7E000000, 0x34000000, 19, 5, 'cbz/cbnz')
# tbz/tbnz (imm14)
hits += scan_branch(0x7E000000, 0x36000000, 14, 5, 'tbz/tbnz')
# ldr literal (imm19)
hits += scan_branch(0x3B000000, 0x18000000, 19, 5, 'ldr-literal')

print(f'\nDIRECT BRANCHES to {TARGET:#x}: {len(hits)}')
for pc, kn, sn, kind in hits:
    print(f'  {kind:12s} at {pc:#x}  {kn}/{sn}')
    # find function start
    fo = None
    for f0, f1, va, k2, s2 in regs:
        if s2.endswith('__text') and va <= pc < va + (f1 - f0):
            fo = f0 + (pc - va); break
    if fo:
        for f in range(fo & ~3, max(0, fo - 0x4000), -4):
            if struct.unpack_from('<I', data, f)[0] == 0xD503245F:
                v2, k2, s2 = va_of(f)
                print(f'      in function starting {v2:#x}  ({k2})')
                break

# ADRP pages
print('\n--- ADRP pages that could contain target page ---')
tp = TARGET & ~0xfff
adrp_sel = (words & np.uint32(0x9F000000)) == np.uint32(0x90000000)
idx = np.nonzero(adrp_sel)[0]
vals = []
for i in idx.tolist():
    w = int(words[i])
    immlo = (w >> 29) & 3
    immhi = (w >> 5) & 0x7ffff
    imm = (immhi << 2) | immlo
    if imm & (1 << 20): imm -= (1 << 21)
    pc, kn, sn = va_of(i * 4)
    if pc is None: continue
    page = (pc & ~0xfff) + (imm << 12)
    if page in (tp, tp - 0x1000, tp + 0x1000, tp - 0x2000, tp + 0x2000):
        vals.append((pc, page, kn, sn))
print(f'matching adrp: {len(vals)}')
for pc, page, kn, sn in vals[:60]:
    print(f'  adrp {page:#x} at {pc:#x}  {kn}/{sn}')

# Full-image low32 value scan (all sections, 8-byte aligned)
print('\n--- low32 fixup-value scan (whole image) ---')
want = np.uint64((TARGET - KC) & 0xFFFFFFFF)
w64 = np.frombuffer(data[: len(data) // 8 * 8], dtype='<u8')
m = np.nonzero((w64 & np.uint64(0xFFFFFFFF)) == want)[0]
print(f'value {int(want):#x} occurrences: {m.size}')
for i in m.tolist():
    fo = i * 8
    va, kn, sn = va_of(fo)
    hi = int(w64[i]) >> 32
    print(f'  fo {fo:#x}  va {va:#x}  {kn}/{sn}  hi32={hi:#010x} auth={int(w64[i])>>63}')

# int32 relative-offset scan: target = table_base + int32 (both directions)
print('\n--- raw int32 value scan (relative jump tables) ---')
i32 = np.frombuffer(data[: len(data) // 4 * 4], dtype='<i4')
for rel in (TARGET & 0xFFFFFFFF,):
    pass
# search for TARGET as absolute 64-bit value anywhere
print('\n--- absolute 64-bit TARGET scan ---')
m2 = np.nonzero(w64 == np.uint64(TARGET))[0]
print(f'abs64 occurrences: {m2.size}')
for i in m2.tolist():
    va, kn, sn = va_of(i * 8)
    print(f'  va {va:#x} {kn}/{sn}')
