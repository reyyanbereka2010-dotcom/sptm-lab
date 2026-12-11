#!/usr/bin/env python3
"""Find who branches into a VA (all branch flavors), kext-scoped."""
import sys
sys.path.insert(0, '/path/to/sptm-lab/lab')
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kcfileset import load_kernel
from arm64_sweep import disasm_all
import capstone

data, ks = load_kernel('/path/to/sptm-lab/lab/kc/kernel-24A446.decompressed')
kk = [v for n, v in ks.items() if 'AppleSEPKeyStore' in n][0]
sec = {sn: (a, s, fo) for seg, sn, a, s, fo in kk.sections}
t0, tsz, tfo = sec['__text']
md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
md.detail = True
insns = list(disasm_all(md, data[tfo:tfo + tsz], t0))

def imm(ins):
    for op in ins.operands:
        if op.type == capstone.arm64.ARM64_OP_IMM:
            return op.imm & 0xffffffffffffffff
    return None

if len(sys.argv) > 1:
    wants = {int(x, 0) for x in sys.argv[1:]}
else:
    wants = {0xfffffff009171828, 0xfffffff00917182c, 0xfffffff009171844}
for ins in insns:
    t = imm(ins)
    if t in wants:
        print(f'{ins.address:#x}  {ins.mnemonic:8s} {ins.op_str}   -> {t:#x}')

print('--- disasm window 0x1717d0..0x171880 ---')
for ins in insns:
    if 0xfffffff0091717d0 <= ins.address < 0xfffffff009171880:
        print(f'{ins.address:#x}  {ins.mnemonic:8s} {ins.op_str}')
