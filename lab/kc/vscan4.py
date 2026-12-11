#!/usr/bin/env python3
"""Exhaustive virtual-dispatch finder for a given slot offset.

Finds indirect calls to vtable slot `imm`:
   autda xV, xS              (PAC form)
   ... <=24 insns ...
      ldr xT, [xV, #imm]                (unsigned)
   or ldr xT, [xV, #imm]! / [xV],#imm   (pre/post index)
   or add xW, xV, #imm ; ldr xT,[xW]
   ... <=14 insns ...
   br/blr/braa/blraa xT

Also lists raw slot-loads (any base) of that imm that are followed by an
indirect branch of the loaded reg (non-PAC form, may include false positives).

Usage: vscan4.py <lo> <hi> <imm>
"""
import sys, struct, collections
B = 0xfffffff007004000
data = open('kernel-24A446.decompressed', 'rb').read()
lo = int(sys.argv[1], 0); hi = int(sys.argv[2], 0); want = int(sys.argv[3], 0)
n = (hi - lo) // 4
w = struct.unpack_from(f'<{n}I', data, lo - B)

def autda(x):
    return x & 0x1f if (x & 0xFFFFFC00) == 0xDAC11800 else None

def ldr_slot(x):
    """return (imm_bytes, rn, rt) for 64-bit ldr immediate unsigned/pre/post."""
    if (x & 0xFFC00000) == 0xF9400000:            # unsigned offset: imm12*8
        return ((x >> 10) & 0xfff) * 8, (x >> 5) & 0x1f, x & 0x1f
    if (x & 0xFFE00C00) in (0xF8400C00, 0xF8400400):  # pre/post: imm9 bytes
        im = (x >> 12) & 0x1ff
        if im & 0x100:
            im -= 0x200
        return im, (x >> 5) & 0x1f, x & 0x1f
    return None

def add_imm(x):
    if (x & 0xFFC00000) == 0x91000000:
        return ((x >> 10) & 0xfff), (x >> 5) & 0x1f, x & 0x1f
    return None

def br_reg(x):
    if (x & 0xFFFFFC1F) in (0xD63F0000, 0xD61F0000):
        return (x >> 5) & 0x1f
    if (x & 0xFE000000) == 0xD6000000:
        return (x >> 5) & 0x1f
    return None

hits = []      # PAC form
raw = []       # any slot load + br (non-PAC form; false-positive prone)
for i in range(n):
    v = autda(w[i])
    if v is not None:
        done = False
        for j in range(1, 25):
            if i + j >= n: break
            d = ldr_slot(w[i + j])
            if d and d[1] == v and d[0] == want:
                for k in range(j + 1, j + 15):
                    if i + k >= n: break
                    b = br_reg(w[i + k])
                    if b == d[2]:
                        hits.append((lo + i * 4, lo + (i + j) * 4, lo + (i + k) * 4))
                        done = True; break
                break
        if done:
            continue
        for j in range(1, 25):
            if i + j >= n: break
            a = add_imm(w[i + j])
            if a and a[1] == v and a[0] == want:
                for j2 in range(j + 1, j + 7):
                    if i + j2 >= n: break
                    d2 = ldr_slot(w[i + j2])
                    if d2 and d2[1] == a[2]:
                        for k in range(j2 + 1, j2 + 15):
                            if i + k >= n: break
                            b = br_reg(w[i + k])
                            if b == d2[2]:
                                hits.append((lo + i * 4, lo + (i + j2) * 4, lo + (i + k) * 4))
                                done = True; break
                        break
                break
    # non-PAC raw
    d = ldr_slot(w[i])
    if d and d[0] == want:
        for k in range(1, 15):
            if i + k >= n: break
            b = br_reg(w[i + k])
            if b == d[2]:
                raw.append((lo + i * 4, lo + (i + k) * 4))
                break

print(f'vscan4 range [{lo:#x},{hi:#x}) imm={want:#x}')
print(f'PAC-form sites: {len(hits)}')
for s, l, b in hits:
    print(f'   autda {s:#x}  seedslot {l:#x}  br {b:#x}')
print(f'raw (any-base) slot-load+branch sites: {len(raw)}')
for s, b in raw[:80]:
    print(f'   slotldr {s:#x}  br {b:#x}')
