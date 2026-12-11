#!/usr/bin/env python3
"""Block/pred analysis for a specific address in the dispatcher CFG."""
import sys, bisect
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
nm, text_base, starts = fs_decode(data, 'com.apple.driver.AppleSEPKeyStore')
starts = sorted(starts)
i = bisect.bisect_left(starts, 0xfffffff00916c778)
DS, DE = starts[i], starts[i + 1]
md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
md.detail = True
insns = list(disasm_all(md, data[tfo:tfo + tsz], t0))
order, blocks = arm64_cfg.build(insns, DS, DE)
preds = arm64_cfg.predecessors(order, blocks)
for a in [int(x, 0) for x in sys.argv[1:]]:
    b = arm64_cfg.block_of(order, a)
    print(f'addr {a:#x} in block {b:#x}')
    blk = blocks[b]
    print('  term:', blk.term, 'succ:', [hex(x) for x in blk.succ])
    print('  insns:')
    for ins in blk.insns[:14]:
        print(f'    {ins.address:#x} {ins.mnemonic} {ins.op_str}')
    print('  preds:', [hex(x) for x in preds.get(b, [])])
