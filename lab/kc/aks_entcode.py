import sys, struct
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kcfileset import load_kernel

path = sys.argv[1] if len(sys.argv) > 1 else '/path/to/sptm-lab/lab/kc/kernel-24A446.decompressed'
data, ks = load_kernel(path)
kk = [v for n, v in ks.items() if 'AppleSEPKeyStore' in n][0]

tsec = None
csec = None
for seg, sn, addr, sz, fo in kk.sections:
    if sn == '__text':
        tsec = (addr, sz, fo)
    if sn == '__cstring':
        csec = (addr, sz, fo)

t0, tsz, tfo = tsec
c0, csz, cfo = csec
BTI_C = 0xd503245f


def u32(o):
    return struct.unpack_from('<I', data, o)[0]


def cstr(va):
    if c0 <= va < c0 + csz:
        fo = cfo + (va - c0)
        e = data.index(b'\x00', fo)
        return data[fo:e].decode('latin1')
    return None


def fstart(fo):
    f = fo & ~3
    while f > fo - 0x2000:
        if u32(f) == BTI_C:
            return t0 + (f - tfo)
        f -= 4
    return None


hits = []
n = tsz // 4
for i in range(n - 3):
    w0 = u32(tfo + i * 4)
    if (w0 & 0x9F000000) != 0x90000000:
        continue
    immlo = (w0 >> 29) & 3
    immhi = (w0 >> 5) & 0x7ffff
    imm = (immhi << 2) | immlo
    if imm & (1 << 20):
        imm -= 1 << 21
    pc = tfo + i * 4
    pva = t0 + (pc - tfo)
    page = (pva & ~0xfff) + (imm << 12)
    rd = w0 & 0x1f
    for j in (1, 2, 3):
        if i + j >= n:
            break
        wj = u32(tfo + (i + j) * 4)
        op = wj & 0x7f000000
        if op in (0x11000000, 0x51000000) and (wj & 0x1f) == rd:
            sh = (wj >> 22) & 1
            off = ((wj >> 10) & 0xfff) << (12 if sh else 0)
            cur = page - off if op == 0x51000000 else page + off
            s = cstr(cur)
            if s and (s.startswith('com.apple.keystore') or s.startswith('com.apple.applekeystore') or 'entitle' in s.lower()):
                hits.append((pva, fstart(pc), s))
            break
        else:
            break
seen = set()
for pcva, fs, s in hits:
    if fs is None:
        print(f'{pcva:#x} in fn (none)  ->  {s}')
        continue
    print(f'{pcva:#x} in fn {fs:#x}  ->  {s}')
