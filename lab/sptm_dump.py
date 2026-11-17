#!/usr/bin/env python3
"""Dump SPTM disassembly at an absolute VA, resolving via each image's own segments."""
import struct
import sys

import os
import sys

import capstone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arm64_sweep import disasm_all  # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
MD.detail = True
MD.skipdata = True


def parse(path):
    buf = open(path, "rb").read()
    ncmds = struct.unpack_from("<I", buf, 16)[0]
    off = 32
    segs = []
    for _ in range(ncmds):
        cmd, csz = struct.unpack_from("<II", buf, off)
        if cmd == 0x19:
            seg = buf[off + 8:off + 24].rstrip(b"\x00").decode()
            vm, vs, fo, fs = struct.unpack_from("<QQQQ", buf, off + 24)
            segs.append((seg, vm, vs, fo, fs))
        off += csz
    return buf, segs


def va_to_off(segs, va):
    for seg, vm, vs, fo, fs in segs:
        if vm <= va < vm + fs:
            return fo + (va - vm)
    return None


def main():
    path, va, ln = sys.argv[1], int(sys.argv[2], 0), int(sys.argv[3], 0)
    buf, segs = parse(path)
    off = va_to_off(segs, va)
    if off is None:
        print(f"{va:#x}: outside all file-backed segments")
        return 1
    for ins in disasm_all(MD, buf[off:off + ln], va):
        print(f"{ins.address:#012x}: {ins.mnemonic:<9}{ins.op_str}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
