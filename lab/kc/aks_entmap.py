#!/usr/bin/env python3
"""Map bl 0x167f90 (entitlement check) callsites in the dispatcher to
selectors and resolve the entitlement string argument (adrp/add before call).
Also map bl 0x916bca8 (op policy) op codes per selector."""
import sys, json, bisect, collections
sys.path.insert(0, '/path/to/sptm-lab/lab')
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kcfileset import load_kernel
from arm64_sweep import disasm_all
import arm64_cfg
import capstone
from funcstarts import decode as fs_decode

data, ks = load_kernel('/path/to/sptm-lab/lab/kc/kernel-24A446.decompressed')
kk = [v for n, v in ks.items() if 'AppleSEPKeyStore' in n][0]
sec = {sn: (a, s, fo) for seg, sn, a, s, fo in kk.sections}
t0, tsz, tfo = sec['__text']
BASE = 0xfffffff007004000

nm, text_base, starts = fs_decode(data, 'com.apple.driver.AppleSEPKeyStore')
starts = sorted(starts)
i = bisect.bisect_left(starts, 0xfffffff00916c778)
DISP_START, DISP_END = starts[i], starts[i + 1]

offs = __import__('struct').unpack_from('<%di' % 0xa9, data, tfo + (0xfffffff009174d30 - t0))
sel_tgt = {k + 1: 0xfffffff00916c868 + offs[k] for k in range(0xa9)}
sel_tgt[0] = 0xfffffff00916c978

md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
md.detail = True
insns = list(disasm_all(md, data[tfo:tfo + tsz], t0))
order, blocks = arm64_cfg.build(insns, DISP_START, DISP_END)

def blk(a):
    return arm64_cfg.block_of(order, a)

reach = {}
blocks_to_sels = collections.defaultdict(set)
for s, t in sel_tgt.items():
    r = arm64_cfg.reachable_from(order, blocks, blk(t))
    reach[s] = r
    for x in r:
        blocks_to_sels[x].add(s)

def sels_at(a):
    return tuple(sorted(blocks_to_sels.get(blk(a), ())))

cr = [(a, sz, fo) for seg, sn, a, sz, fo in kk.sections if sn == '__cstring'][0]

def cstr(va):
    a, sz, fo = cr
    if not (a <= va < a + sz):
        return None
    o = fo + (va - a)
    e = data.index(b'\x00', o)
    return data[o:e].decode('latin1')

by = {x.address: x for x in insns}
print('=== bl 0x167f90 (entitlement check) sites in dispatcher ===')
for k, ins in enumerate(insns):
    if ins.mnemonic == 'bl' and ins.operands and (ins.operands[-1].imm & 0xffffffffffffffff) == 0xfffffff009167f90:
        # scan back for adrp+add to build x0
        s = None
        for j in range(k - 6, k):
            if insns[j].mnemonic == 'add' and insns[j].op_str.startswith('x0, x0'):
                try:
                    off = int(insns[j].op_str.split('#')[1], 0)
                except Exception:
                    off = 0
                for m in range(j - 4, j):
                    if insns[m].mnemonic == 'adrp' and insns[m].op_str.startswith('x0'):
                        page = insns[m].operands[1].imm & 0xffffffffffffffff
                        s = page + off
                        break
                break
        print(f'  {ins.address:#x} x0={s and hex(s)} {cstr(s) if s else "?"} sels={sels_at(ins.address)}')

print('\n=== bl 0x916bca8 (op policy) sites: op code (w1) per selector ===')
for k, ins in enumerate(insns):
    if ins.mnemonic == 'bl' and ins.operands and (ins.operands[-1].imm & 0xffffffffffffffff) == 0xfffffff00916bca8:
        # find last mov w1,#imm before
        op = None
        for j in range(k - 1, k - 8, -1):
            if insns[j].mnemonic == 'mov' and insns[j].op_str.startswith('w1'):
                op = insns[j].op_str.split('#')[-1]
                break
        print(f'  {ins.address:#x} op={op} sels={sels_at(ins.address)}')
