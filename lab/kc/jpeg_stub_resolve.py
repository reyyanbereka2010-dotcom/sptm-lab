"""Resolve AppleJPEG chained-fixup import stubs to real targets."""
import struct, bisect, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from arm64_sweep import disasm_all

KC = "kernel-24A446.decompressed"
f = open(KC, "rb").read()
ncmds = struct.unpack_from("<I", f, 16)[0]
segs = []
off = 32
for _ in range(ncmds):
    cmd, cmdsize = struct.unpack_from("<II", f, off)
    if cmd == 0x19:
        name = f[off+8:off+24].rstrip(b"\0").decode()
        vmaddr, vmsize, fileoff, filesize = struct.unpack_from("<QQQQ", f, off+24)
        segs.append((name, vmaddr, vmsize, fileoff, filesize))
    off += cmdsize
BASE = segs[0][1]

def v2f(v):
    for name, va, vs, fo, fs in segs:
        if va <= v < va + fs and fs > 0:
            return fo + (v - va)
    return None

def dec(word):
    return BASE + (word & 0xFFFFFFFF) if word else 0

symd = json.load(open(KC + ".symbols.json"))
syms = sorted((int(k), v) for k, v in symd.items())
addrs = [a for a, _ in syms]
def nm(t):
    i = bisect.bisect_right(addrs, t) - 1
    return syms[i][1] + ("+0x%x" % (t - syms[i][0]) if t != syms[i][0] else "") if i >= 0 else "?"

def got_target(vmaddr):
    o = v2f(vmaddr)
    w = struct.unpack_from("<Q", f, o)[0]
    return dec(w), w

# stub: adrp x17,page / add x17,off / ldr x16,[x17] / braa
import capstone
from capstone.arm64 import *
md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
md.detail = True

def resolve_stub(va):
    off = v2f(va)
    page = None; disp = None
    for i in disasm_all(md, f[off:off+16], va):
        if i.mnemonic == 'adrp':
            page = int(i.op_str.split('#')[1], 16)
        elif i.mnemonic == 'add' and page is not None:
            disp = int(i.op_str.split('#')[1], 16)
            break
    if page is None or disp is None:
        return None
    return got_target(page + disp)

for va in [0xfffffff008c94e08, 0xfffffff008c95358, 0xfffffff008c70c2c,
           0xfffffff008c6f9fc, 0xfffffff008c6fa08, 0xfffffff008c6ee64,
           0xfffffff008c6eefc, 0xfffffff008c710b0, 0xfffffff008c72350,
           0xfffffff008c72764, 0xfffffff008c71bb4, 0xfffffff008c73268,
           0xfffffff008c72bc8]:
    r = resolve_stub(va)
    if r:
        t, w = r
        print('%s -> %s (%s)  raw=%016x' % (hex(va), hex(t), nm(t), w))
    else:
        print('%s -> not a stub' % hex(va))
