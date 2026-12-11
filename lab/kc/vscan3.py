#!/usr/bin/env python3
"""PAC virtual-dispatch finder (fixed).

Matches:
    autda xV, xS            (V = authenticated vtable pointer register)
    ... <=14 insns ...
    ldr   xT, [xV, #imm]            (DIRECT form -- preferred)
  or
    add   xW, xV, #imm ; ldr xT,[xW]
    ... <=10 insns ...
    blraa/braa/blr xT

Reports site VA + slot offset imm. Scans a VA range.

Usage: vscan3.py <lo> <hi> [imm-filter]
"""
import sys, struct, collections
B = 0xfffffff007004000
data = open('kernel-24A446.decompressed', 'rb').read()
lo = int(sys.argv[1], 0); hi = int(sys.argv[2], 0)
n = (hi - lo) // 4
words = struct.unpack_from(f'<{n}I', data, lo - B)

def is_autda(w):
    if (w & 0xFFFFFC00) == 0xDAC11800:
        return (w >> 5) & 0x1f, w & 0x1f
    return None

def ldr_imm(w):
    if (w & 0xFFC00000) == 0xF9400000:
        return ((w >> 10) & 0xfff) * 8, (w >> 5) & 0x1f, w & 0x1f
    return None

def add_imm(w):
    if (w & 0xFFC00000) == 0x91000000:
        return ((w >> 10) & 0xfff), (w >> 5) & 0x1f, w & 0x1f
    return None

def branch_reg(w):
    if (w & 0xFFFFFC1F) in (0xD63F0000, 0xD61F0000):
        return (w >> 5) & 0x1f
    if (w & 0xFE000000) == 0xD6000000:
        return (w >> 5) & 0x1f
    return None

sites = []
immcount = collections.Counter()
for i in range(n):
    a = is_autda(words[i])
    if not a:
        continue
    vreg = a[1]
    got = False
    # DIRECT form first
    for j in range(1, 15):
        if i + j >= n: break
        d = ldr_imm(words[i + j])
        if d and d[1] == vreg:
            imm, rn, rt = d
            for k in range(j + 1, j + 11):
                if i + k >= n: break
                b = branch_reg(words[i + k])
                if b == rt:
                    sites.append((lo + i * 4, imm, vreg, lo + (i + k) * 4))
                    immcount[imm] += 1
                    got = True
                    break
            break
    if got:
        continue
    # ADD form
    for j in range(1, 15):
        if i + j >= n: break
        ad = add_imm(words[i + j])
        if ad and ad[1] == vreg:
            imm, rn, rd = ad
            for j2 in range(j + 1, j + 7):
                if i + j2 >= n: break
                d2 = ldr_imm(words[i + j2])
                if d2 and d2[1] == rd:
                    for k in range(j2 + 1, j2 + 11):
                        if i + k >= n: break
                        b = branch_reg(words[i + k])
                        if b == d2[2]:
                            sites.append((lo + i * 4, imm, vreg, lo + (i + k) * 4))
                            immcount[imm] += 1
                            got = True
                            break
                    break
            break

print(f'PAC vdispatch sites in [{lo:#x},{hi:#x}): {len(sites)}')
print('imm histogram (top 30):')
for imm, c in immcount.most_common(30):
    print(f'   imm={imm:#x}  count={c}')
if len(sys.argv) > 3:
    want = int(sys.argv[3], 0)
    print(f'--- sites with imm=={want:#x} ---')
    for s, imm, v, b in sites:
        if imm == want:
            print(f'   {s:#x}  slot {imm:#x}  br @ {b:#x}')
