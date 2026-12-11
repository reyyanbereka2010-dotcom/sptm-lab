import sys, struct
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kcfileset import load_kernel

path = sys.argv[1] if len(sys.argv) > 1 else '/path/to/sptm-lab/lab/kc/kernel-24A446.decompressed'
kextname = sys.argv[2] if len(sys.argv) > 2 else 'AppleSEPKeyStore'

data, ks = load_kernel(path)
kk = [v for n, v in ks.items() if kextname in n][0]
BASE = 0xfffffff007004000
# kext text ranges
tranges = []
for seg, sn, addr, sz, fo in kk.sections:
    if sn == '__text':
        tranges.append((addr, addr + sz))


def dec(w):
    return BASE + (w & 0xffffffff)


def in_text(t):
    return any(a <= t < b for a, b in tranges)


for seg, sn, addr, sz, fo in kk.sections:
    if seg not in ('__DATA_CONST', '__DATA', '__TEXT'):
        continue
    if sn in ('__text',):
        continue
    n = sz // 8
    if n < 8:
        continue
    # scan every 8-byte aligned start for stride-0x28 (5-word) runs where +0 is a text ptr
    words = struct.unpack_from('<%dQ' % n, data, fo)
    for stride_words in (5, 6):  # 0x28, 0x30
        i = 0
        while i + stride_words * 3 <= n:
            good = 0
            k = i
            while k + stride_words <= n and in_text(dec(words[k])) and dec(words[k]) != 0:
                # plausibility: the four u32 between are smallish or 0xffffffff
                good += 1
                k += stride_words
            if good >= 3:
                print(f'== {seg}.{sn} va={addr + i * 8:#x} stride={stride_words*8:#x} entries>={good}')
                for e in range(min(good, 12)):
                    base_i = i + e * stride_words
                    fn = dec(words[base_i])
                    rest = words[base_i + 1:base_i + stride_words]
                    u32s = []
                    for w in rest:
                        u32s.append(w & 0xffffffff)
                        u32s.append((w >> 32) & 0xffffffff)
                    print(f'   [{e}] fn={fn:#x}  ' + ' '.join(f'{u:#010x}' for u in u32s))
                print()
                i = k
            else:
                i += 1
