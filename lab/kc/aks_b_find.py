import sys, struct, re
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kcfileset import load_kernel
import capstone

path = '/path/to/sptm-lab/lab/kc/kernel-24B119.decompressed'
data, ks = load_kernel(path)
kk = [v for n, v in ks.items() if 'AppleSEPKeyStore' in n][0]
print('kext', kk.name, 'base', hex(kk.base_va))
tsec = None
for seg, sn, addr, sz, fo in kk.sections:
    if sn == '__text':
        tsec = (addr, sz, fo)
t0, tsz, tfo = tsec
print(f'__text {t0:#x} sz {tsz:#x}')
md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
md.detail = True
code = data[tfo:tfo + tsz]
insns = list(md.disasm(code, t0))
print(f'{len(insns)} insns')
# find adr ; add X, adrreg, X ; br X
cands = []
for i in range(len(insns) - 2):
    a = insns[i]
    b = insns[i + 1]
    c = insns[i + 2]
    if a.mnemonic == 'adr' and b.mnemonic == 'add' and c.mnemonic == 'br':
        cands.append((a.address, a.op_str, b.op_str, c.op_str))
print(f'jump-table dispatch candidates: {len(cands)}')
for x in cands[:40]:
    print('  ', hex(x[0]), '|', x[1], ';', x[2], ';', x[3])
