#!/usr/bin/env python3
"""agx_bl.py — whole-image BL/BLR scan for direct callers of target VAs.
Uses capstone; bl/b imm operand is reliable.

Usage: agx_bl.py <kernel.decompressed> <va> [<va> ...]
"""
import struct
import sys

import capstone

LC_SEGMENT_64 = 0x19
LC_FILESET_ENTRY = 0x35 | 0x80000000
MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True
# skipdata: otherwise the whole-segment scan halts at the first undecodable
# word and reports a false "0 callers".
MD.skipdata = True


def all_text_segs(data):
    out = []

    def scan(base_off, label):
        n = struct.unpack_from("<I", data, base_off + 16)[0]
        o = base_off + 32
        for _ in range(n):
            c, s = struct.unpack_from("<II", data, o)
            if c == LC_SEGMENT_64:
                sn = data[o + 8:o + 24].split(b"\0")[0].decode()
                v, vs, fo, fs = struct.unpack_from("<QQQQ", data, o + 24)
                if sn in ("__TEXT_EXEC",) or (sn == "__TEXT" and _ == 1):
                    out.append((label, sn, v, vs, fo))
            o += s
    scan(0, "KERNEL")
    n = struct.unpack_from("<I", data, 16)[0]
    o = 32
    for _ in range(n):
        c, s = struct.unpack_from("<II", data, o)
        if c == LC_FILESET_ENTRY:
            fv, ffo, eid = struct.unpack_from("<QQQ", data, o + 8)
            nm = data[o + eid:o + s].split(b"\0")[0].decode()
            scan(ffo, nm)
        o += s
    return out


def main():
    data = open(sys.argv[1], "rb").read()
    targets = {int(a, 0) for a in sys.argv[2:]}
    hits = 0
    for label, sn, v, vs, fo in all_text_segs(data):
        insns = MD.disasm(data[fo:fo + vs], v)
        for ins in insns:
            if ins.mnemonic != "bl":
                continue
            if ins.operands and ins.operands[0].type == capstone.arm64.ARM64_OP_IMM:
                t = ins.operands[0].imm & 0xFFFFFFFFFFFFFFFF
                if t in targets:
                    hits += 1
                    print(f"  BL {label}/{sn} {ins.address:#x} -> {t:#x}")
    print(f"direct BL callers: {hits}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
