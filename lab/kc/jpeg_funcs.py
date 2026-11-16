#!/usr/bin/env python3
"""1) Find const-data words (chained-fixup encoded) whose decoded targets land
   in the AppleJPEG kext function range; print hit clusters.
2) Mini arm64 decode (adrp/add/ldr/ret/b/bl) of the JPEG user-client
   overrides to find referenced const data addresses."""
import os, struct
KC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kernel-24A446.decompressed")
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
    if word == 0:
        return 0
    return BASE + (word & 0xFFFFFFFF)

JPEG_LO, JPEG_HI = 0xfffffff008c6b000, 0xfffffff008d00000

# ---- 1) data-word hits into JPEG range
import sys
if "--funcs-only" not in sys.argv:
    for name, va, vs, fo, fs in segs:
        if name not in ("__DATA_CONST", "__DATA", "__DATA_SPTM", "__DATA_DIRTY"):
            continue
        hits = []
        for o in range(fo, fo + fs - 8, 8):
            w = struct.unpack_from("<Q", f, o)[0]
            if w and JPEG_LO <= dec(w) < JPEG_HI:
                hits.append(o)
        if not hits:
            continue
        # cluster hits within 256 bytes
        clusters = []
        cur = [hits[0]]
        for h in hits[1:]:
            if h - cur[-1] <= 256:
                cur.append(h)
            else:
                clusters.append(cur)
                cur = [h]
        clusters.append(cur)
        print("== seg %s: %d hits, %d clusters" % (name, len(hits), len(clusters)))
        for cl in clusters:
            lo, hi = cl[0] - 64, cl[-1] + 64
            lo = max(lo, fo)
            print("  cluster %s..%s (%d hits)" % (hex(BASE + (lo - fo)), hex(BASE + (hi - fo)), len(cl)))
            for o in range(lo, hi, 8):
                w = struct.unpack_from("<Q", f, o)[0]
                d = dec(w)
                mark = " <<<" if o in cl else ""
                print("    %s: %016x -> %s%s" % (hex(BASE + (o - fo)), w, hex(d), mark))

# ---- 2) mini arm64 decode of functions
FUNCS = [0xfffffff008c7b410, 0xfffffff008c7adf8]
NINSTR = 200
REGS = ["x%d" % i for i in range(31)] + ["xzr"]

def dec_instr(pc, ins):
    """Return human string for common arm64 instrs."""
    op = ins >> 24
    # ADRP: 1xx10000 immlo(2) Rd(5) immhi(19)  -> bits: op=ins>>24 &0x9F==0x90
    if (ins & 0x9F000000) == 0x90000000:
        rd = ins & 0x1F
        immlo = (ins >> 29) & 0x3
        immhi = (ins >> 5) & 0x7FFFF
        imm = (immhi << 2) | immlo
        if imm & (1 << 20):
            imm -= (1 << 21)
        page = ((pc >> 12) + imm) << 12
        return "%s = adrp 0x%x" % (REGS[rd], page)
    if (ins & 0xFF800000) == 0x91000000:  # ADD imm (64-bit, sh=0)
        rd = ins & 0x1F
        rn = (ins >> 5) & 0x1F
        imm12 = (ins >> 10) & 0xFFF
        sh = (ins >> 22) & 1
        imm = imm12 << (12 if sh else 0)
        return "%s = %s + 0x%x" % (REGS[rd], REGS[rn], imm)
    if (ins & 0xFFC00000) == 0xF9400000:  # LDR unsigned imm 64
        rt = ins & 0x1F
        rn = (ins >> 5) & 0x1F
        imm12 = (ins >> 10) & 0xFFF
        return "%s = [%s + 0x%x]" % (REGS[rt], REGS[rn], imm12 * 8)
    if ins == 0xD65F03C0:
        return "RET"
    if (ins & 0xFC000000) == 0x94000000:  # BL
        off26 = ins & 0x3FFFFFF
        if off26 & (1 << 25):
            off26 -= (1 << 26)
        return "bl 0x%x" % ((pc + off26 * 4) & 0xFFFFFFFFFFFF)
    if (ins & 0xFC000000) == 0x14000000:  # B
        off26 = ins & 0x3FFFFFF
        if off26 & (1 << 25):
            off26 -= (1 << 26)
        return "b 0x%x" % ((pc + off26 * 4) & 0xFFFFFFFFFFFF)
    if (ins & 0xFC000000) == 0x34000000 or (ins & 0xFF000000) == 0x35000000:
        return "cbz/cbnz ..."
    if (ins & 0x7E000000) == 0x34000000:
        return "cbz family"
    return ".word %08x" % ins

for fn in FUNCS:
    fo = v2f(fn)
    if fo is None:
        print("no fileoff for", hex(fn))
        continue
    print("\n== func %s (fileoff %s)" % (hex(fn), hex(fo)))
    regs = {}
    for i in range(NINSTR):
        pc = fn + i * 4
        ins = struct.unpack_from("<I", f, fo + i * 4)[0]
        s = dec_instr(pc, ins)
        if "adrp" in s:
            try:
                rd = int(s.split()[0][1:])
                regs[rd] = int(s.split()[3], 16)
            except (ValueError, IndexError):
                pass
        elif " + 0x" in s and s.startswith("x"):
            try:
                parts = s.split()
                rd = int(parts[0][1:].replace("zr", "31"))
                rnp = parts[2].strip(",")
                if rnp == "xzr":
                    rn = 31
                elif rnp.startswith("x"):
                    rn = int(rnp[1:])
                else:
                    rn = None
                imm = int(parts[4], 16)
            except (ValueError, IndexError):
                rn = None
            if rn is not None and rn in regs:
                addr = regs[rn] + imm
                regs[rd] = addr
                s += "   ; -> 0x%x" % addr
                fo2 = v2f(addr)
                if fo2 is not None:
                    w = struct.unpack_from("<Q", f, fo2)[0]
                    s += " (word=%016x dec=%s)" % (w, hex(dec(w)))
        print("  %5x: %s" % (pc & 0xFFF, s))
