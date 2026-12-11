#!/usr/bin/env python3
"""Find indirect calls to vtable slot 4 (offset 0x20) that use an unauthenticated
two-step load:
    ldr  xV, [xO, #off]      ; V = vtable pointer read from memory
    ... <=16 insns ...
    ldr  xT, [xV, #0x20]     ; slot 4
    ... <=12 insns ...
    blr/blraa/braa/br xT
Scans a VA range. Usage: slot4.py <lo> <hi>
"""
import sys, struct
B = 0xfffffff007004000
data = open('kernel-24A446.decompressed', 'rb').read()
lo = int(sys.argv[1], 0); hi = int(sys.argv[2], 0)
n = (hi - lo) // 4
w = struct.unpack_from(f'<{n}I', data, lo - B)

def ldr64(w0):
    if (w0 & 0xFFC00000) == 0xF9400000:
        return ((w0 >> 10) & 0xfff) * 8, (w0 >> 5) & 0x1f, w0 & 0x1f
    if (w0 & 0xFFE00C00) == 0xF8400C00:
        im = (w0 >> 12) & 0x1ff
        if im & 0x100: im -= 0x200
        return im * 8, (w0 >> 5) & 0x1f, w0 & 0x1f
    return None

def branch_reg(w0):
    if (w0 & 0xFFFFFC1F) in (0xD63F0000, 0xD61F0000):
        return (w0 >> 5) & 0x1f
    if (w0 & 0xFE000000) == 0xD6000000:
        return (w0 >> 5) & 0x1f
    return None

hits = []
for i in range(n):
    d = ldr64(w[i])
    if not d:
        continue
    _, rn, rv = d
    if rv in (31,):
        continue
    # find slot-4 load off rv within 16 insns
    for j in range(1, 17):
        if i + j >= n: break
        d2 = ldr64(w[i + j])
        if d2 and d2[1] == rv and d2[0] == 0x20:
            for k in range(j + 1, j + 13):
                if i + k >= n: break
                b = branch_reg(w[i + k])
                if b == d2[2]:
                    hits.append((lo + i * 4, lo + (i + j) * 4, lo + (i + k) * 4))
                    break
            break

print(f'untagged slot-4 dispatch sites in [{lo:#x},{hi:#x}): {len(hits)}')
for s, l, b in hits[:100]:
    print(f'   vtload {s:#x}  slot4ldr {l:#x}  br {b:#x}')
