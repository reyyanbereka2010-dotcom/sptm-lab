import sys, struct
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kcfileset import load_kernel

path = sys.argv[1] if len(sys.argv) > 1 else '/path/to/sptm-lab/lab/kc/kernel-24A446.decompressed'
data, ks = load_kernel(path)
kk = [v for n, v in ks.items() if 'AppleSEPKeyStore' in n][0]
BASE = 0xfffffff007004000
# va_to_off for kext
def fo_of(va):
    for seg, sn, addr, sz, fo in kk.sections:
        if addr <= va < addr + sz:
            return fo + (va - addr)
    return None

# jump table
tbl_va = 0xfffffff009174d30
base_pc = 0xfffffff00916c868
cnt = 0xa9
tfo = fo_of(tbl_va)
print(f'jump table at {tbl_va:#x} fo {tfo:#x}, {cnt} entries, base {base_pc:#x}')
offs = struct.unpack_from('<%di' % cnt, data, tfo)
sel_targets = {}
for idx in range(cnt):
    sel = idx + 1  # indexed by selector-1
    tgt = base_pc + offs[idx]
    sel_targets[sel] = tgt

for sel in (0, 1, 2, 3, 16, 5, 6, 8, 19, 20, 21, 32, 33, 34, 36, 37, 38, 39, 17, 35):
    print(f'  sel {sel:#4x} ({sel:3d}) -> {sel_targets.get(sel, "n/a") if sel in sel_targets else "handled-before-table"}::' +
          (f'{sel_targets[sel]:#x}' if sel in sel_targets else ''))

# search vtable for the dispatcher
vt_va = 0xfffffff007ed2a58
vtfo = fo_of(vt_va)
print(f'\nvtable @ {vt_va:#x} fo {vtfo:#x}; searching for dispatcher 0x916c778')
for i in range(0, 130):
    w = struct.unpack_from('<Q', data, vtfo + i * 8)[0]
    t = BASE + (w & 0xffffffff)
    if t in (0xfffffff00916c778,):
        print(f'  *** slot {i} (byte {i*8:#x}) = {t:#x}')
# also print slot 86,87 raw
for i in (86, 87):
    w = struct.unpack_from('<Q', data, vtfo + i * 8)[0]
    print(f'  slot {i}: {BASE + (w & 0xffffffff):#x}')
