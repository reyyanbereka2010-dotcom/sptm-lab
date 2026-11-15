#!/usr/bin/env python3
"""agx_adrp_range.py — scan every kext __TEXT_EXEC for adrp(+add) pairs whose
result VA falls inside [lo, hi). Decodes adrp from the raw encoding (capstone's
imm for adrp is unreliable here).

Usage: agx_adrp_range.py <kernel.decompressed> <lo> <hi> [--kext NAME]
                         [--adds N]   # allow up to N consecutive adds (default 2)
"""
import struct
import sys

LC_SEGMENT_64 = 0x19
LC_FILESET_ENTRY = 0x35 | 0x80000000


def sx(v, bits):
    m = 1 << (bits - 1)
    return (v ^ m) - m


def filesets(data):
    n = struct.unpack_from("<I", data, 16)[0]
    o = 32
    for _ in range(n):
        c, s = struct.unpack_from("<II", data, o)
        if c == LC_FILESET_ENTRY:
            fv, ffo, eid = struct.unpack_from("<QQQ", data, o + 8)
            nm = data[o + eid:o + s].split(b"\0")[0].decode()
            yield nm, ffo
        o += s


def seg(data, base, name):
    n = struct.unpack_from("<I", data, base + 16)[0]
    o = base + 32
    for _ in range(n):
        c, s = struct.unpack_from("<II", data, o)
        if c == LC_SEGMENT_64:
            sn = data[o + 8:o + 24].split(b"\0")[0].decode()
            v, vs, fo, fs = struct.unpack_from("<QQQQ", data, o + 24)
            if sn == name:
                return v, vs, fo
        o += s
    return None


def main():
    data = open(sys.argv[1], "rb").read()
    lo = int(sys.argv[2], 0)
    hi = int(sys.argv[3], 0)
    only = None
    if "--kext" in sys.argv:
        only = sys.argv[sys.argv.index("--kext") + 1]
    max_adds = 2
    if "--adds" in sys.argv:
        max_adds = int(sys.argv[sys.argv.index("--adds") + 1])
    total = 0
    for nm, ffo in filesets(data):
        if only and nm != only:
            continue
        r = seg(data, ffo, "__TEXT_EXEC")
        if not r:
            continue
        v, vs, fo = r
        blob = data[fo:fo + vs]
        n = len(blob) // 4
        words = struct.unpack_from("<%dI" % n, blob, 0)
        for i in range(n):
            w = words[i]
            # adrp: op=1 bit31, mask 0x9F000000 == 0x90000000
            if (w & 0x9F000000) != 0x90000000:
                continue
            pc = v + i * 4
            immlo = (w >> 29) & 3
            immhi = (w >> 5) & 0x7FFFF
            imm = sx((immhi << 2) | immlo, 21) << 12
            target = (pc & ~0xFFF) + imm
            rd = w & 0x1F
            res = target
            # follow consecutive adds on same reg
            adds = 0
            j = i + 1
            while j < n and adds < max_adds:
                w2 = words[j]
                # add (imm, 64-bit): 1x10001x0...; mask 0xFF800000 == 0x91000000
                if (w2 & 0x7F800000) == 0x11000000 and (w2 & 0x80000000) == 0x80000000 \
                        and ((w2 >> 22) & 1) == 0:
                    # ADD (immediate) 64-bit: bit31=1 sf, bits 30:24=0010001
                    pass
                if (w2 & 0xFF000000) == 0x91000000:
                    rn = (w2 >> 5) & 0x1F
                    rdd = w2 & 0x1F
                    sh = (w2 >> 22) & 1
                    imm12 = (w2 >> 10) & 0xFFF
                    if rn == rd and rdd == rd:
                        val = imm12 << (12 if sh else 0)
                        res += val
                        adds += 1
                        j += 1
                        continue
                break
            if lo <= res < hi:
                total += 1
                print(f"  {nm:24s} insn@0x{pc:x} -> {res:#x}")
    print(f"total: {total}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
