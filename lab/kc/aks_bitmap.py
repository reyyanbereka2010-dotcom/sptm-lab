#!/usr/bin/env python3
"""Map entitlement strings -> this+0xf0 bit in fn 0x916adcc (client flag cache)."""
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
cr = [(a, sz, fo) for seg, sn, a, sz, fo in kk.sections if sn == '__cstring'][0]

def cstr(va):
    a, sz, fo = cr
    if not (a <= va < a + sz):
        return None
    o = fo + (va - a)
    e = data.index(b'\x00', o)
    return data[o:e].decode('latin1')

md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
md.detail = True
insns = list(disasm_all(md, data[tfo:tfo + tsz], t0))
lo, hi = 0xfffffff00916adcc, 0xfffffff00916b0ec
seg = [x for x in insns if lo <= x.address < hi]

def imm(x):
    for op in x.operands:
        if op.type == capstone.arm64.ARM64_OP_IMM:
            return op.imm & 0xffffffffffffffff
    return None

cur_ent = None
for k, ins in enumerate(seg):
    if ins.mnemonic == 'bl' and imm(ins) == 0xfffffff009167f90:
        s_va = None
        for j in range(k - 6, max(k - 10, 0), -1):
            if seg[j].mnemonic == 'add' and seg[j].op_str.startswith('x0, x0'):
                try:
                    o2 = int(seg[j].op_str.split('#')[1], 0)
                except Exception:
                    o2 = 0
                for mm in range(j - 4, j):
                    if seg[mm].mnemonic == 'adrp' and seg[mm].op_str.startswith('x0'):
                        s_va = (seg[mm].operands[1].imm & 0xffffffffffffffff) + o2
                        break
                break
        cur_ent = (ins.address, cstr(s_va) if s_va else None)
        print(f'ENT  @{ins.address:#x}: {cur_ent[1]}')
        continue
    if ins.mnemonic in ('strh', 'str') and '[x19, #0xf0]' in ins.op_str:
        # look back a few for mov/movk/and/orr immediates
        vals = []
        for j in range(max(k - 8, 0), k):
            m = seg[j]
            mm2 = re.match(r'w\d+, #(-?0x[0-9a-f]+)', m.op_str)
            if m.mnemonic in ('mov', 'movz', 'movk') and mm2:
                vals.append(m.op_str)
        print(f'  SET  @{ins.address:#x} after {cur_ent and hex(cur_ent[0])}: {vals}')
