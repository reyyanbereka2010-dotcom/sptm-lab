#!/usr/bin/env python3
"""AppleJPEGDriver 23E254 selector audit (static).

[INPUT]: flat kernelcache.release.iPhone17,5; kext_regions/va_of from
         lab/kext_callers.py; capstone.
[OUTPUT]: decodes the IOExternalMethodDispatch2022 table at 0xfffffff007efd530,
          resolves each per-selector thunk to its real AppleJPEGDriver handler,
          and dumps handler disassembly for the struct selectors.
[POS]: host-side static analysis; no device interaction.
"""
import os
import struct
import sys

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN
from capstone.arm64 import ARM64_OP_IMM, ARM64_OP_REG, ARM64_OP_MEM

HERE = os.path.dirname(os.path.abspath(__file__))
LAB = os.path.dirname(HERE)
ROOT = os.path.dirname(LAB)
sys.path.insert(0, LAB)
from kext_callers import kext_regions, va_of  # noqa: E402

KB = 0xFFFF_FFF0_0700_4000
KC = os.path.join(ROOT, "lab", "kc", "23E254", "23E254__iPhone17,5",
                  "kernelcache.release.iPhone17,5")
data = open(KC, "rb").read()
regions = kext_regions(data)

TABLE = 0xFFFF_FFF0_07EF_D530
NSEL = 10
ROW = 0x28

md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
md.detail = True


def foff(va):
    for f0, f1, v0, kn, sn in regions:
        if v0 <= va < v0 + (f1 - f0):
            return f0 + (va - v0)
    return None


def fixup(word):
    return KB + (word & 0xFFFFFFFF)


def nm(va):
    for f0, f1, v0, kn, sn in regions:
        if v0 <= va < v0 + (f1 - f0):
            return f"{kn}/{sn}+0x{va - v0:x}"
    return "?"


def dis(va, n=0x60):
    fo = foff(va)
    if fo is None:
        return
    code = data[fo:fo + n]
    for i in md.disasm(code, va):
        ann = ""
        if i.mnemonic in ("bl", "b", "cbz", "cbnz", "tbz", "tbnz") and \
                i.operands and i.operands[0].type == ARM64_OP_IMM:
            t = i.operands[0].imm
            ann = "  ; -> " + nm(t)
        print(f"    {i.address:016x}  {i.mnemonic:<7} {i.op_str}{ann}")


def main():
    print(f"== dispatch table @ 0x{TABLE:x} (fo 0x{foff(TABLE):x}) ==")
    thunks = []
    for sel in range(NSEL):
        b = foff(TABLE) + sel * ROW
        w = struct.unpack_from("<Q", data, b)[0]
        fn = fixup(w)
        si = struct.unpack_from("<I", data, b + 8)[0]
        sin = struct.unpack_from("<I", data, b + 0xC)[0]
        so = struct.unpack_from("<I", data, b + 0x10)[0]
        sout = struct.unpack_from("<I", data, b + 0x14)[0]
        asyn = data[b + 0x18]
        ent = struct.unpack_from("<Q", data, b + 0x20)[0]
        thunks.append(fn)
        print(f"  sel{sel}: fn=0x{fn:x} scantIn={si} structIn=0x{sin:x} "
              f"scantOut={so} structOut=0x{sout:x} async={asyn} "
              f"entRaw=0x{ent:016x}")

    print("\n== per-selector thunk disassembly ==")
    for sel, t in enumerate(thunks):
        end = thunks[sel + 1] if sel + 1 < NSEL else t + 0x60
        print(f"\n-- sel{sel} thunk 0x{t:x} (span 0x{end-t:x}) --")
        fo = foff(t)
        for i in md.disasm(data[fo:fo + (end - t)], t):
            ann = ""
            if i.mnemonic in ("bl", "b", "cbz", "cbnz") and i.operands and \
                    i.operands[0].type == ARM64_OP_IMM:
                ann = "  ; -> " + nm(i.operands[0].imm)
            print(f"    {i.address:016x}  {i.mnemonic:<7} {i.op_str}{ann}")


if __name__ == "__main__":
    main()
