from capstone import *
from capstone.arm64 import *
import os, struct, json, bisect, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from arm64_sweep import disasm_all
BASE = 0xfffffff007004000
img = open('kernel-24A446.decompressed', 'rb').read()
symd = json.load(open('kernel-24A446.decompressed.symbols.json'))
syms = sorted((int(k), v) for k, v in symd.items())
addrs = [a for a, _ in syms]
def nm(t):
    i = bisect.bisect_right(addrs, t) - 1
    if i >= 0:
        a, n = syms[i]
        return n + ('+0x%x' % (t - a) if t != a else '')
    return '?'

md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
md.detail = True
va = 0xfffffff00aa8166c
off = va - BASE
prev = {}
for i in disasm_all(md, img[off:off+0x400], va):
    ann = ''
    if i.mnemonic == 'adrp':
        prev[i.reg_name(i.operands[0].reg)] = (i.operands[1].imm & 0xfffffffff) << 12
    elif i.mnemonic == 'add' and len(i.operands) == 3 and i.reg_name(i.operands[1].reg) in prev and i.operands[2].type == ARM64_OP_IMM:
        base = prev[i.reg_name(i.operands[1].reg)]
        tgt = base + i.operands[2].imm
        ann = ' ; -> ' + hex(tgt) + ' ' + nm(tgt)
        # try decode data at target via __DATA_CONST mapping
        try:
            doff = tgt - 0xfffffff007bbc000 + 0xbb8000
            w = struct.unpack('<I', img[doff:doff+4])[0]
            ann += ' [w=0x%x -> %s]' % (w, hex(BASE + (w & 0xFFFFFFFF)))
        except Exception:
            pass
    elif i.mnemonic in ('bl', 'b') and i.operands and i.operands[0].type == ARM64_OP_IMM:
        ann = ' ; ' + nm(i.operands[0].imm)
    print('%-16x %-8s %s%s' % (i.address, i.mnemonic, i.op_str, ann))
    if i.mnemonic == 'ret' and i.address > va + 0x100:
        break
