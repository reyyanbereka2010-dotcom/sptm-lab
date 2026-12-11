#!/usr/bin/env python3
"""Scan a function for IOExternalMethodArguments-field loads and bl calls."""
import sys, re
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
lo, hi = int(sys.argv[1], 0), int(sys.argv[2], 0)
for ins in disasm_all(md, data[tfo:tfo + tsz], t0):
    if not (lo <= ins.address < hi):
        continue
    if ins.mnemonic.startswith('ldr') and re.search(r'\[x\d+, #0x(20|28|30|38|40|48|50|58|60|68|70)\]', ins.op_str):
        print(f'{ins.address:#x} {ins.mnemonic} {ins.op_str}')
    if ins.mnemonic in ('bl', 'b'):
        t = ins.operands[-1].imm & 0xffffffffffffffff
        if ins.mnemonic == 'bl':
            print(f'{ins.address:#x} BL {t:#x}')
        elif not (lo <= t < hi):
            print(f'{ins.address:#x} B  {t:#x}')
