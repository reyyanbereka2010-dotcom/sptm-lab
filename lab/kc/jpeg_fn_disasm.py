from capstone import *
from capstone.arm64 import *
import json, bisect, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from arm64_sweep import disasm_all
BASE = 0xfffffff007004000
img = open('kernel-24A446.decompressed', 'rb').read()
symd = json.load(open('kernel-24A446.decompressed.symbols.json'))
syms = sorted((int(k), v) for k, v in symd.items())
addrs = [a for a, _ in syms]
def nm(t):
    i = bisect.bisect_right(addrs, t) - 1
    return (syms[i][1] + ('+0x%x' % (t - syms[i][0]) if t != syms[i][0] else '')) if i >= 0 else '?'
md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN); md.detail = True
import sys
fn = int(sys.argv[1], 16); N = int(sys.argv[2]) if len(sys.argv) > 2 else 120
off = fn - BASE
for i in disasm_all(md, img[off:off+N*4], fn):
    ann = ''
    if i.mnemonic in ('bl', 'b') and i.operands and i.operands[0].type == ARM64_OP_IMM:
        ann = ' ; ' + nm(i.operands[0].imm)
    print('  %x %-7s %s%s' % (i.address, i.mnemonic, i.op_str, ann))
    if i.mnemonic == 'ret' and i.address > fn + 8:
        break
