#!/usr/bin/env python3
"""Disassemble one or more [start,size] function bodies from the kext."""
import sys, bisect
sys.path.insert(0, '/path/to/sptm-lab/lab')
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kcfileset import load_kernel
from arm64_sweep import disasm_all
import capstone

data, ks = load_kernel('/path/to/sptm-lab/lab/kc/kernel-24A446.decompressed')
kk = [v for n, v in ks.items() if 'AppleSEPKeyStore' in n][0]
sec = {sn: (a, s, fo) for seg, sn, a, s, fo in kk.sections}
t0, tsz, tfo = sec['__text']

from funcstarts import decode as fs_decode
nm, text_base, starts = fs_decode(data, 'com.apple.driver.AppleSEPKeyStore')
starts = sorted(starts)

md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
md.detail = True
insns = list(disasm_all(md, data[tfo:tfo + tsz], t0))
by = {i.address: i for i in insns}

for spec in sys.argv[1:]:
    a_s, b_s = spec.split('-')
    a, b = int(a_s, 0), int(b_s, 0)
    print(f'===== {a:#x}..{b:#x} =====')
    for ins in insns:
        if a <= ins.address < b:
            print(f'{ins.address:#x}  {ins.mnemonic:8s} {ins.op_str}')
