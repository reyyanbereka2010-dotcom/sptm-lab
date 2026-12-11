import sys, struct
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kcfileset import load_kernel

path = sys.argv[1] if len(sys.argv) > 1 else '/path/to/sptm-lab/lab/kc/kernel-24A446.decompressed'
data, ks = load_kernel(path)
kk = [v for n, v in ks.items() if 'AppleSEPKeyStore' in n][0]
BASE = 0xfffffff007004000
# cstring range
crange = None
for seg, sn, addr, sz, fo in kk.sections:
    if sn == '__cstring':
        crange = (addr, addr + sz, fo)


def dec(w):
    return BASE + (w & 0xffffffff)


def cstr_at(va):
    if not (crange[0] <= va < crange[1]):
        return None
    fo = crange[2] + (va - crange[0])
    e = data.index(b'\x00', fo)
    return data[fo:e].decode('latin1')


print('=== pointers into kext __cstring (BASE+low32 decode) ===')
for seg, sn, addr, sz, fo in kk.sections:
    if seg not in ('__DATA_CONST', '__DATA', '__TEXT'):
        continue
    n = sz // 8
    for i in range(n):
        w = struct.unpack_from('<Q', data, fo + i * 8)[0]
        t = dec(w)
        if crange[0] <= t < crange[1]:
            s = cstr_at(t)
            print(f'{addr + i * 8:#x}  -> {t:#x}  {s}')
