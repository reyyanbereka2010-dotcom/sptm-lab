#!/usr/bin/env python3
"""Diff cg_shading_type5_draw between two CoreGraphics builds.

Mach-O 64 parsing: find the segment containing the target VA, compute fileoff,
extract the function bytes, disassemble both, and report instruction-level
differences plus the set of differing opcodes.

Usage: diff_shading_24A446_24B156.py
"""
import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN

PAIRS = [
    ("24A446", ".analysis/glyph_24A446/out/CoreGraphics", 0x183D741A4, 0x183D74D60),
    ("24B156", ".analysis/glyph_24B156/out/CoreGraphics", 0x183C5CE60, 0x183C5DA1C),
]


def seg_for_va(data, va):
    """Return (fileoff_of_segment, vmaddr_of_segment) for the segment holding va."""
    ncmds = struct.unpack_from("<I", data, 16)[0]
    off = 32
    for _ in range(ncmds):
        cmd, cmdsize = struct.unpack_from("<II", data, off)
        if cmd == 0x19:  # LC_SEGMENT_64
            vmaddr, vmsize, fileoff, filesize = struct.unpack_from("<QQQQ", data, off + 24)
            if vmaddr <= va < vmaddr + vmsize:
                return fileoff, vmaddr
        off += cmdsize
    return None, None


md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)

funcs = {}
for name, path, va0, va1 in PAIRS:
    d = open(path, "rb").read()
    fo_seg, vm_seg = seg_for_va(d, va0)
    fo = fo_seg + (va0 - vm_seg)
    size = va1 - va0
    blob = d[fo:fo + size]
    insns = list(md.disasm(blob, va0, count=0))
    funcs[name] = insns
    print(f"{name}: {len(insns)} instructions, {size} bytes, seg fileoff {fo_seg:#x} vm {vm_seg:#x}")

a, b = funcs["24A446"], funcs["24B156"]
print(f"\ninstruction counts: 24A446={len(a)}  24B156={len(b)}")

n = min(len(a), len(b))
diffs = 0
for i in range(n):
    ia, ib = a[i], b[i]
    if ia.bytes != ib.bytes:
        diffs += 1
        if diffs <= 30:
            print(f"[{i:>4}] {ia.address:#x}: {ia.mnemonic:<9}{ia.op_str}")
            print(f"       {ib.address:#x}: {ib.mnemonic:<9}{ib.op_str}")

print(f"\nTOTAL differing instruction slots: {diffs} of {n}")
if len(a) != len(b):
    print(f"length differs: {len(a)} vs {len(b)}")
