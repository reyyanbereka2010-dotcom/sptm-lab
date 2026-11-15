#!/usr/bin/env python3
"""agx_addr_refs.py — find code reaching a VA inside [lo,hi) via
  adrp R,page [+ add R,R,#imm]* then a memory access [R,#off] / [R].
Only adrp's target is decoded from raw bits (capstone's adrp imm is unusable);
everything else uses capstone's structured operands.

Usage: agx_addr_refs.py <kernel.decompressed> <lo> <hi> [--kext NAME]
"""
import struct
import sys

import capstone

LC_SEGMENT_64 = 0x19
LC_FILESET_ENTRY = 0x35 | 0x80000000
MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True
# Without skipdata capstone stops at the first undecodable word, so a whole
# __TEXT_EXEC scan silently ends early (AGXG14P decoded 64k of 182k insns).
MD.skipdata = True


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
            yield data[o + eid:o + s].split(b"\0")[0].decode(), ffo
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


def adrp_target(pc, w):
    immlo = (w >> 29) & 3
    immhi = (w >> 5) & 0x7FFFF
    return (pc & ~0xFFF) + (sx((immhi << 2) | immlo, 21) << 12)


def main():
    data = open(sys.argv[1], "rb").read()
    lo = int(sys.argv[2], 0)
    hi = int(sys.argv[3], 0)
    only = None
    if "--kext" in sys.argv:
        only = sys.argv[sys.argv.index("--kext") + 1]
    for nm, ffo in filesets(data):
        if only and nm != only:
            continue
        r = seg(data, ffo, "__TEXT_EXEC")
        if not r:
            continue
        v, vs, fo = r
        insns = list(MD.disasm(data[fo:fo + vs], v))
        for i, ins in enumerate(insns):
            if ins.mnemonic != "adrp":
                continue
            pc = ins.address
            raw = struct.unpack_from("<I", data, fo + (pc - v))[0]
            val = adrp_target(pc, raw)
            rd = ins.operands[0].reg
            j = i + 1
            steps = 0
            while j < len(insns) and steps < 8:
                nx = insns[j]
                m = nx.mnemonic
                if m == "add" and len(nx.operands) == 3 and nx.operands[0].type == capstone.arm64.ARM64_OP_REG \
                        and nx.operands[1].type == capstone.arm64.ARM64_OP_REG and nx.operands[2].type == capstone.arm64.ARM64_OP_IMM \
                        and nx.operands[1].reg == rd and nx.operands[0].reg == rd:
                    val += nx.operands[2].imm
                    j += 1
                    steps += 1
                    continue
                # memory access [rd, #off] or [rd]
                # capstone: operands[...] with type MEM, mem.base == rd
                for op in nx.operands:
                    if op.type == capstone.arm64.ARM64_OP_MEM and op.mem.base == rd:
                        addr = val + op.mem.disp
                        if lo <= addr < hi:
                            # enclosing fn = last bti c / pacibsp before
                            print(f"  {nm:22s} {nx.address:#x} {m:6s} -> {addr:#x}  (adrp@{pc:#x})")
                if m in ("adrp", "b", "bl", "ret", "br", "blr", "cbz", "cbnz", "tbz", "tbnz"):
                    break
                if m.startswith("b.") or m.startswith("cb"):
                    break
                j += 1
                steps += 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
