#!/usr/bin/env python3
"""Classify every 0x4321 constant site: JSON-ish dump of +-N insns around it.

A 'producer' writes the dword to a buffer (str wN,[xM],#4 right after movz);
a 'consumer' loads a dword and compares (ldr ...; movz; cmp; b.ne).
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import capstone
from dis_va import build_segments, va2fo

HERE = os.path.dirname(os.path.abspath(__file__))
KC = {"a446": os.path.join(HERE, "kernel-24A446.decompressed"),
      "b119": os.path.join(HERE, "kernel-24B119.decompressed")}

SITES = {
    "a446": [
        0xFFFFFFF0090B1060, 0xFFFFFFF0090B1088, 0xFFFFFFF00949424C,
        0xFFFFFFF0094BC7F8, 0xFFFFFFF009647490, 0xFFFFFFF00A1F101C,
        0xFFFFFFF00A1F15F8, 0xFFFFFFF00A1F169C, 0xFFFFFFF00A1F1C78,
        0xFFFFFFF00A3E852C, 0xFFFFFFF00A3E8568, 0xFFFFFFF00A3E997C,
        0xFFFFFFF00A3E99B8, 0xFFFFFFF00A3EBA90, 0xFFFFFFF00A3EBACC,
        0xFFFFFFF00A3ECF00, 0xFFFFFFF00A3ED3E8, 0xFFFFFFF00A3ED4A4,
        0xFFFFFFF00A3EEC8C,
    ],
    "b119": [
        0xFFFFFFF0090E9F60, 0xFFFFFFF0090E9F88, 0xFFFFFFF0094CE3EC,
        0xFFFFFFF0094F6A98, 0xFFFFFFF009578D88, 0xFFFFFFF009683EF4,
        0xFFFFFFF00A23101C, 0xFFFFFFF00A2315F8, 0xFFFFFFF00A23169C,
        0xFFFFFFF00A231C78, 0xFFFFFFF00A429340, 0xFFFFFFF00A42937C,
        0xFFFFFFF00A42A790, 0xFFFFFFF00A42A7CC, 0xFFFFFFF00A42C8A4,
        0xFFFFFFF00A42C8E0, 0xFFFFFFF00A42DD14, 0xFFFFFFF00A42E1FC,
        0xFFFFFFF00A42E2B8, 0xFFFFFFF00A42FAA0,
    ],
}


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "a446"
    data = open(KC[which], "rb").read()
    segl = build_segments(data)
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
    for s in SITES[which]:
        va = s
        fo, kname, sname = va2fo(segl, va)
        if fo is None:
            print(f"### {va:#x}  NOT MAPPED")
            continue
        lo = fo - 10 * 4
        print(f"### {va:#x}  ({kname}/{sname})")
        for insn in md.disasm(data[lo: fo + 11 * 4], va - 10 * 4):
            mark = ">>" if insn.address == va else "  "
            print(f"{mark}{insn.address:#018x}:  {insn.mnemonic:8s} {insn.op_str}")
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
