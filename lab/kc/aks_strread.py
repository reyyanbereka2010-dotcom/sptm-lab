#!/usr/bin/env python3
"""Read cstrings at given VAs from the AppleSEPKeyStore kext __cstring."""
import sys
sys.path.insert(0, '/path/to/sptm-lab/lab')
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kcfileset import load_kernel
data, ks = load_kernel('/path/to/sptm-lab/lab/kc/kernel-24A446.decompressed')
kk = [v for n, v in ks.items() if 'AppleSEPKeyStore' in n][0]
cr = [(a, sz, fo) for seg, sn, a, sz, fo in kk.sections if sn == '__cstring'][0]
for va in [int(x, 0) for x in sys.argv[1:]]:
    a, sz, fo = cr
    o = fo + (va - a)
    e = data.index(b'\x00', o)
    print(f'{va:#x}: {data[o:e].decode("latin1")!r}')
