#!/usr/bin/env python3
"""WKDM adjudication helper: disasm a VA range and dump data in A446/B119.

Usage:
  wkdm_dump.py dis <va> <count>            # disassemble count insns at VA
  wkdm_dump.py data <va> <nbytes>          # dump nbytes as hex words from VA
  wkdm_dump.py fnstarts <lo> <hi>          # function starts (LC_FUNCTION_STARTS) in [lo,hi)
Defaults to kernel-24A446.decompressed; pass --k to switch.
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import capstone
from dis_va import build_segments, va2fo
from funcstarts import decode as fs_decode

HERE = os.path.dirname(os.path.abspath(__file__))
KC = {"a446": os.path.join(HERE, "kernel-24A446.decompressed"),
      "b119": os.path.join(HERE, "kernel-24B119.decompressed")}


def load(which):
    data = open(KC[which], "rb").read()
    return data, build_segments(data)


def va2sva(segl, va):
    """Segment vmaddr + offset for VA (i.e. VA as seen in this file)."""
    for sva, eva, sfo, kname, sname in segl:
        if sva <= va < eva:
            return sva, eva, sfo, kname, sname
    return None


def main():
    which = "a446"
    args = [a for a in sys.argv[1:] if a != "--k"]
    if "--k" in sys.argv:
        which = sys.argv[sys.argv.index("--k") + 1]
    data, segl = load(which)
    mode = args[0]
    if mode == "dis":
        va = int(args[1], 0)
        n = int(args[2]) if len(args) > 2 else 40
        fo, kname, sname = va2fo(segl, va)
        print(f"# {which}: VA {va:#x} -> fileoff {fo:#x} in {kname}/{sname}")
        md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
        for insn in md.disasm(data[fo:fo + n * 4], va):
            print(f"{insn.address:#018x}:  {insn.mnemonic:8s} {insn.op_str}")
    elif mode == "data":
        va = int(args[1], 0)
        n = int(args[2], 0)
        fo, kname, sname = va2fo(segl, va)
        print(f"# {which}: VA {va:#x} -> fileoff {fo:#x} in {kname}/{sname}")
        for i in range(0, n, 16):
            chunk = data[fo + i: fo + i + 16]
            print(f"{va + i:#018x}: " + " ".join(f"{b:02x}" for b in chunk))
    elif mode == "fnstarts":
        lo, hi = int(args[1], 0), int(args[2], 0)
        nm, text_base, starts = fs_decode(data, "com.apple.kernel")
        sel = [s for s in starts if lo <= s < hi]
        print(f"# {nm}: {len(sel)} function starts in [{lo:#x},{hi:#x})")
        for s in sel:
            print(f"{s:#018x}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
