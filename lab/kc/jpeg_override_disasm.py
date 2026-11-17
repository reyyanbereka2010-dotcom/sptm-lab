#!/usr/bin/env python3
"""Disassemble AppleJPEGDriverUserClient vtable overrides (esp. the
externalMethod candidate at vtable slot 187 = 0xfffffff008c7b0b4) with
capstone: annotate adrp+add cstring refs, bl targets, cmp/cbz targets."""
import struct, bisect, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from arm64_sweep import disasm_all
import capstone

KC = "/Users/USER/sptm-lab/lab/kc/kernel-24A446.decompressed"
SYM = KC + ".symbols.json"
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

syms = {int(k): v for k, v in json.load(open(SYM)).items()}
saddrs = sorted(syms)
def nearest(v):
    i = bisect.bisect(saddrs, v)
    if i and 0 <= v - saddrs[i-1] < 0x4000:
        return syms[saddrs[i-1]] + "+0x%x" % (v - saddrs[i-1])
    return None

def cstring_at(vm):
    o = v2f(vm)
    if o is None:
        return None
    end = f.find(b"\0", o)
    if end < 0 or end - o > 200:
        return None
    try:
        s = f[o:end].decode("ascii")
        return s if s and all(32 <= c < 127 for c in f[o:min(o+4, end)]) else None
    except UnicodeDecodeError:
        return None

md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
md.detail = True

REGVAL = {}

def annotate(ins):
    a = []
    m = ins.mnemonic
    op = ins.op_str
    if m == "adrp":
        reg = op.split(",")[0]
        page = int(op.split("#")[1], 16)
        REGVAL[reg] = page
    elif m == "add" and "#" in op:
        parts = op.split(", ")
        if len(parts) == 3 and parts[0] in REGVAL and parts[1] in REGVAL:
            addr = REGVAL[parts[1]] + int(parts[2].lstrip("#"), 16)
            REGVAL[parts[0]] = addr
            s = cstring_at(addr)
            a.append("-> 0x%x" % addr)
            if s:
                a.append('"%s"' % s)
            else:
                fa = v2f(addr)
                if fa is not None:
                    w = struct.unpack_from("<Q", f, fa)[0]
                    a.append("[0x%x]=%016x dec=%s" % (addr, w, hex(dec(w))))
    elif m == "bl":
        tgt = int(op.lstrip("#"), 16)
        a.append("%s" % (nearest(tgt) or hex(tgt)))
    elif m in ("cbz", "cbnz") and ", #" in op.replace(",#", ", #"):
        a.append("-> 0x%x" % int(op.split(", #")[1].split(",")[0], 16))
    return "  ".join(a)

FUNCS = [
    ("base externalMethod prologue", 0xfffffff00a9c17a8, 0xfffffff00a9c18d0),
]
for name, lo, hi in FUNCS:
    print("\n==== %s: %s..%s ====" % (name, hex(lo), hex(hi)))
    fo = v2f(lo)
    code = f[fo:fo + (hi - lo)]
    REGVAL.clear()
    for ins in disasm_all(md, code, lo):
        print("  %08x: %-8s %-40s %s" % (ins.address, ins.mnemonic, ins.op_str, annotate(ins)))
