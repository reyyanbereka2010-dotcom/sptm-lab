import sys, struct
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kcfileset import load_kernel

path = sys.argv[1] if len(sys.argv) > 1 else '/path/to/sptm-lab/lab/kc/kernel-24A446.decompressed'
data, ks = load_kernel(path)
kk = [v for n, v in ks.items() if 'AppleSEPKeyStore' in n][0]
for seg, sn, addr, sz, fo in kk.sections:
    if sn in ('__cstring',):
        blob = data[fo:fo + sz]
        off = 0
        for s in blob.split(b'\x00'):
            if len(s) >= 4:
                print(f'{addr + off:#x}  {s.decode("latin1")}')
            off += len(s) + 1
