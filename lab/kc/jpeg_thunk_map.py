from capstone import *
from capstone.arm64 import *
import struct, json, bisect, os, sys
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
TABLE = 0xfffffff007e2f7f8
FOFF = 0xfffffff007bbc000 - 0xbb8000
def rd32(va): return struct.unpack('<I', img[va - FOFF: va - FOFF + 4])[0]
def ptr(va): return BASE + (rd32(va) & 0xFFFFFFFF)

# Resolve every thunk first: each selector's disassembly window must stop at
# the NEXT thunk (or at the first `b`/`ret`), otherwise a fixed-size window
# over-runs into the following thunk and reports that thunk's tail-call as
# this selector's handler.
THUNKS = [ptr(TABLE + 40 * sel) for sel in range(10)]

for sel in range(10):
    fn = THUNKS[sel]
    end = THUNKS[sel + 1] if sel + 1 < len(THUNKS) else fn + 0xa0
    print('==== selector %d thunk %s (%s) window=%d' % (
        sel, hex(fn), nm(fn), end - fn))
    off = fn - BASE
    for i in disasm_all(md, img[off:off + (end - fn)], fn):
        ann = ''
        if i.mnemonic in ('bl', 'b') and i.operands and i.operands[0].type == ARM64_OP_IMM:
            ann = ' ; ' + nm(i.operands[0].imm)
        print('  %-14x %-7s %s%s' % (i.address, i.mnemonic, i.op_str, ann))
        if i.mnemonic in ('ret', 'b') and i.address > fn + 8:
            break
