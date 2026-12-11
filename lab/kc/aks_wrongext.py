import sys, struct
sys.path.insert(0, '/path/to/sptm-lab/lab')
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kext_callers import kext_regions, va_of

path = sys.argv[1] if len(sys.argv) > 1 else '/path/to/sptm-lab/lab/kc/kernel-24A446.decompressed'
data = open(path, 'rb').read()
regs = kext_regions(data)

# 1) find VA of string at fileoff 0xb1489
i = data.find(b'wrong externalMethod for IOUserClient2022')
fo = i
va, kn, sn = va_of(regs, fo)
print(f'string fileoff {fo:#x} -> va {va:#x} in {kn}/{sn}: {data[fo:fo+40]}')

# 2) find adrp+add that computes this va, anywhere in the image
target = va
hits = []
n = len(data) // 4
words = struct.unpack_from('<%dI' % n, data, 0)
for i in range(n - 3):
    w0 = words[i]
    if (w0 & 0x9F000000) != 0x90000000:
        continue
    immlo = (w0 >> 29) & 3
    immhi = (w0 >> 5) & 0x7ffff
    imm = (immhi << 2) | immlo
    if imm & (1 << 20):
        imm -= 1 << 21
    pc = i * 4
    page = (pc & ~0xfff) + (imm << 12)
    rd = w0 & 0x1f
    for j in (1, 2, 3):
        if i + j >= n:
            break
        wj = words[i + j]
        op = wj & 0x7f000000
        if op in (0x11000000, 0x51000000) and (wj & 0x1f) == rd:
            sh = (wj >> 22) & 1
            off = ((wj >> 10) & 0xfff) << (12 if sh else 0)
            cur = page - off if op == 0x51000000 else page + off
            if cur == target:
                pva, pkn, psn = va_of(regs, pc)
                hits.append((pc, pva, pkn, psn))
print(f'refs to {target:#x}: {len(hits)}')
for pc, pva, pkn, psn in hits[:20]:
    print(f'  fileoff {pc:#x} va {pva:#x} {pkn}/{psn}')
