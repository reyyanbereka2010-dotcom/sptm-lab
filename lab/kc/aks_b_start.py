import sys, struct, re
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kcfileset import load_kernel
import capstone

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True
path = '/path/to/sptm-lab/lab/kc/kernel-24B119.decompressed'
data, ks = load_kernel(path)
kk = [v for n, v in ks.items() if 'AppleSEPKeyStore' in n][0]
t0 = None
for seg, sn, addr, sz, fo in kk.sections:
    if sn == '__text':
        t0 = (addr, sz, fo)
t0v, tsz, tfo = t0
code = data[tfo:tfo + tsz]
for insn in MD.disasm(code, t0v):
    if insn.mnemonic == 'mov' and insn.op_str == 'w20, #0x2c2':
        print(f'mov w20,#0x2c2 at {insn.address:#x}')
# also find functions calling the dispatcher-ish
