import sys, struct
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kcfileset import load_kernel

data, ks = load_kernel('/path/to/sptm-lab/lab/kc/kernel-24A446.decompressed')
kk = [v for n, v in ks.items() if 'AppleSEPKeyStore' in n][0]
BASE = 0xfffffff007004000
tlo = 0xfffffff00915bfa0
thi = 0xfffffff00915bfa0 + 0x407bc


def dec(w):
    return BASE + (w & 0xffffffff)


def in_text(t):
    return tlo <= t < thi


for seg, sn, addr, sz, fo in kk.sections:
    if sn in ('__text', '__auth_stubs'):
        continue
    if seg not in ('__DATA_CONST', '__DATA', '__TEXT'):
        continue
    n = sz // 8
    if n < 8:
        continue
    words = struct.unpack_from('<%dQ' % n, data, fo)
    i = 0
    runs = []
    while i < n:
        if in_text(dec(words[i])):
            j = i
            while j < n and in_text(dec(words[j])):
                j += 1
            if j - i >= 4:
                runs.append((i, j))
            i = j
        else:
            i += 1
    for (i, j) in runs:
        print(f'{seg}.{sn} va={addr + i * 8:#x} len={j - i} ptrs')
        for k in range(i, min(j, i + 18)):
            print(f'    +{k * 8:#04x} {dec(words[k]):#x}')
        print()
