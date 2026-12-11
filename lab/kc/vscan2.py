#!/usr/bin/env python3
"""Find every registered (PAC) virtual-dispatch site:
    autda xR, xS          (or ldr xR,[obj] ; autda xR,...)
    ...  (<=6 insns) ...
    ldr   xT, [xR, #imm]  (or add xR2,xR,#imm ; ldr xT,[xR2])
    ...  (<=6 insns) ...
    blraa/braa/blr xT
Reports the slot offset imm and the site VA. Scans a VA range.
"""
import sys, struct, collections
sys.path.insert(0, '/path/to/sptm-lab/lab')
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
B = 0xfffffff007004000
data = open('kernel-24A446.decompressed', 'rb').read()
lo = int(sys.argv[1], 0); hi = int(sys.argv[2], 0)
n = (hi - lo) // 4
words = struct.unpack_from(f'<{n}I', data, lo - B)

def is_autda(w):
    # AUTDA xRt, xRn : 1101 1010 1100 0001 0 -> 0xDAC11800 base
    if (w & 0xFFFFFC00) == 0xDAC11800:
        return (w >> 5) & 0x1f, w & 0x1f   # (Rn source, Rt dest)
    return None

def ldr_imm(w):
    if (w & 0xFFC00000) == 0xF9400000:
        return ((w >> 10) & 0xfff) * 8, (w >> 5) & 0x1f, w & 0x1f
    if (w & 0xFFE00C00) == 0xF8400C00:
        imm = (w >> 12) & 0x1ff
        if imm & 0x100: imm -= 0x200
        return imm * 8, (w >> 5) & 0x1f, w & 0x1f
    return None

def add_imm(w):
    # ADD (immediate) 64-bit: 1001 0001 00 imm12 Rn Rd
    if (w & 0xFFC00000) == 0x91000000:
        return ((w >> 10) & 0xfff), (w >> 5) & 0x1f, w & 0x1f  # imm (bytes), Rn, Rd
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
    _, vreg = a
    # look for a load off vreg within 8 insns
    for j in range(1, 9):
        if i + j >= n: break
        d = ldr_imm(words[i + j])
        if d and d[1] == vreg:
            imm, rn, rt = d
            for k in range(j + 1, j + 9):
                if i + k >= n: break
                b = branch_reg(words[i + k])
                if b == rt:
                    sites.append((lo + i * 4, imm, vreg, lo + (i + k) * 4))
                    immcount[imm] += 1
                    break
            break
        ad = add_imm(words[i + j])
        if ad and ad[1] == vreg:
            imm, rn, rd = ad
            for j2 in range(j + 1, j + 6):
                if i + j2 >= n: break
                d2 = ldr_imm(words[i + j2])
                if d2 and d2[1] == rd:
                    for k in range(j2 + 1, j2 + 9):
                        if i + k >= n: break
                        b = branch_reg(words[i + k])
                        if b == d2[2]:
                            sites.append((lo + i * 4, imm, vreg, lo + (i + k) * 4))
                            immcount[imm] += 1
                            break
                    break
            break

print(f'PAC vdispatch sites in [{lo:#x},{hi:#x}): {len(sites)}')
print('imm histogram (top 40):')
for imm, c in immcount.most_common(40):
    print(f'   imm={imm:#x}  count={c}')
if len(sys.argv) > 3:
    want = int(sys.argv[3], 0)
    print(f'--- sites with imm=={want:#x} ---')
    for s, imm, v, b in sites:
        if imm == want:
            print(f'   {s:#x}  slot {imm:#x}  br @ {b:#x}')
