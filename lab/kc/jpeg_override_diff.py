#!/usr/bin/env python3
"""Diff AppleJPEGDriverUserClient vtable vs IOUserClient vtable to find
overrides; decode each JPEG-local override with the mini disassembler to
spot the one that returns &sMethods[index] (adrp/add of a const table)."""
import os, struct, json, bisect
KC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kernel-24A446.decompressed")
SYM = os.path.realpath(KC) + ".symbols.json"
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
byname = {v: k for k, v in syms.items()}
def symaddr(n):
    return byname.get(n)

uc_vt = symaddr("vtable for IOUserClient")
jc_vt = symaddr("vtable for AppleJPEGDriverUserClient")
print("IOUserClient vtable @", hex(uc_vt) if uc_vt else None)
print("AppleJPEGDriverUserClient vtable @", hex(jc_vt))
saddrs = sorted(syms)
def nearest(v):
    i = bisect.bisect(saddrs, v)
    if i and 0 <= v - saddrs[i-1] < 0x4000:
        return syms[saddrs[i-1]] + "+0x%x" % (v - saddrs[i-1])
    return None

uf, jf = v2f(uc_vt), v2f(jc_vt)
print("overrides (slot, jf target, uf target, nearest):")
overrides = []
for i in range(400):
    jw = struct.unpack_from("<Q", f, jf + i*8)[0]
    fn = dec(jw)
    if 0xfffffff008c6b000 <= fn < 0xfffffff008d00000:
        overrides.append((i, fn))
        print("  [%3d] %s  %s" % (i, hex(fn), nearest(fn) or ""))

print("\n==== IOUserClient base vtable slots (resolved) ====")
for i in range(140):
    w = struct.unpack_from("<Q", f, uf + i*8)[0]
    d = dec(w)
    jw = struct.unpack_from("<Q", f, jf + i*8)[0]
    jd = dec(jw)
    diff = "  <-- OVERRIDE" if d != jd else ""
    if diff or i in (0,1,7,14,86):
        print("  [%3d] base=%s %-45s jpeg=%s%s" % (i, hex(d), (nearest(d) or "")[:45], hex(jd), diff))

REGS = ["x%d" % i for i in range(31)] + ["xzr"]
def dec_instr(pc, ins):
    if (ins & 0x9F000000) == 0x90000000:
        rd = ins & 0x1F
        immlo = (ins >> 29) & 0x3
        immhi = (ins >> 5) & 0x7FFFF
        imm = (immhi << 2) | immlo
        if imm & (1 << 20):
            imm -= (1 << 21)
        return ("adrp", rd, ((pc >> 12) + imm) << 12)
    if (ins & 0xFF800000) == 0x91000000:
        rd = ins & 0x1F
        rn = (ins >> 5) & 0x1F
        imm12 = (ins >> 10) & 0xFFF
        sh = (ins >> 22) & 1
        return ("add", rd, rn, imm12 << (12 if sh else 0))
    return None

def dec_instr2(ins, pc):
    """extra mnemonics for control flow analysis"""
    if (ins & 0x7F800000) == 0x71000000 or (ins & 0xFF000000) == 0xF1000000:
        rd = ins & 0x1F
        rn = (ins >> 5) & 0x1F
        imm12 = (ins >> 10) & 0xFFF
        sh = (ins >> 22) & 1
        return "cmp x%d, 0x%x" % (rn, imm12 << (12 if sh else 0))
    if (ins & 0x7E000000) == 0x34000000:
        off19 = (ins >> 5) & 0x7FFFF
        if off19 & (1 << 18):
            off19 -= (1 << 19)
        rt = ins & 0x1F
        nz = "nz" if (ins >> 24) & 1 else "z"
        return "cb%s x%d, 0x%x" % (nz, rt, pc + off19*4)
    if (ins & 0x7E000000) == 0x36000000:
        off14 = (ins >> 5) & 0x3FFF
        if off14 & (1 << 13):
            off14 -= (1 << 14)
        rt = ins & 0x1F
        bit = (ins >> 19) & 0x1F
        nz = "nz" if (ins >> 24) & 1 else "z"
        return "tb%s x%d, #%d, 0x%x" % (nz, rt, bit, pc + off14*4)
    if (ins & 0xFF000000) == 0x54000000:
        off19 = (ins >> 5) & 0x7FFFF
        if off19 & (1 << 18):
            off19 -= (1 << 19)
        cond = ins & 0xF
        return "b.%x 0x%x" % (cond, pc + off19*4)
    if (ins & 0xFF800000) in (0x52800000, 0x12800000, 0xD2800000, 0xF2800000):
        rd = ins & 0x1F
        imm16 = (ins >> 5) & 0xFFFF
        hw = (ins >> 21) & 3
        return "movz/movk x%d, #0x%x, lsl %d" % (rd, imm16, 16*hw)
    if (ins & 0xFF800000) == 0x72E00000 or (ins & 0xFFC00000) == 0x72A00000:
        rd = ins & 0x1F
        imm16 = (ins >> 5) & 0xFFFF
        return "movk x%d, #0x%x" % (rd, imm16)
    return None

fn = 0xfffffff008c7af98
fo = v2f(fn)
regs = {}
for i in range(160):
    pc = fn + i*4
    ins = struct.unpack_from("<I", f, fo + i*4)[0]
    r = dec_instr(pc, ins)
    extra = ""
    if r:
        if r[0] == "adrp":
            regs[r[1]] = r[2]
            extra = "adrp x%d, 0x%x" % (r[1], r[2])
        else:
            _, rd, rn, imm = r
            if rn in regs:
                addr = regs[rn] + imm
                regs[rd] = addr
                extra = "; -> 0x%x" % addr
                fa = v2f(addr)
                if fa is not None:
                    w = struct.unpack_from("<Q", f, fa)[0]
                    d = dec(w)
                    extra += " (word=%016x dec=%s %s)" % (w, hex(d), nearest(d) or "")
    # also annotate bl
    if (ins & 0xFC000000) == 0x94000000:
        off26 = ins & 0x3FFFFFF
        if off26 & (1 << 25):
            off26 -= (1 << 26)
        tgt = pc + off26*4
        extra = "bl %s" % (nearest(tgt) or hex(tgt))
    print("  %08x: %08x  %s" % (pc & 0xFFFFFFFF, ins, extra))

# strings dump around the referenced string block
print("\n==== strings 0x7517c00..0x7517d40 ====")
fa = v2f(0xfffffff007517c00)
blob = f[fa:fa+0x140]
for part in blob.split(b"\0"):
    if part:
        print("   ", part.decode("latin1"))

for slot, fn in overrides:
    fo = v2f(fn)
    print("\n== override slot %d @ %s" % (slot, hex(fn)))
    regs = {}
    datas = []
    for i in range(64):
        ins = struct.unpack_from("<I", f, fo + i*4)[0]
        r = dec_instr(fn + i*4, ins)
        if not r:
            continue
        if r[0] == "adrp":
            regs[r[1]] = r[2]
        else:
            _, rd, rn, imm = r
            if rn in regs:
                addr = regs[rn] + imm
                regs[rd] = addr
                datas.append(addr)
                print("   data ref -> 0x%x" % addr)
    # dump data refs that are in const segments
    for addr in set(datas):
        fa = v2f(addr)
        if fa is None:
            continue
        ws = [struct.unpack_from("<Q", f, fa + k*8)[0] for k in range(6)]
        print("   @0x%x words: %s" % (addr, " ".join("%016x" % w for w in ws)))
        print("      dec: %s" % " ".join(hex(dec(w)) for w in ws))
