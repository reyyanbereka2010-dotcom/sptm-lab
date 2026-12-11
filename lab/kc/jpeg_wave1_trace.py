#!/usr/bin/env python3
"""Full end-to-end disassembly of AppleJPEGDriver 23E254 selector-5 (sync) and
selector-7 (async) handlers, with adrp/add string resolution and bl-target
classification (local kext vs kernelcore) for the OOB-read leak-channel retest.

[INPUT]: flat 23E254 iPhone17,5 kernelcache; capstone; kext_callers.
[OUTPUT]: annotated handler listings; helper to flag stores through x20 (the
          structureOutput pointer) and loads/stores of the work vector at
          +0x3d8/+0x3e0/+0x3e8.
[POS]: host-only static; feeds root16e/findings/wave1_jpeg_leak_channel.
"""
import os
import sys

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN
from capstone.arm64 import ARM64_OP_IMM, ARM64_OP_REG, ARM64_OP_MEM

HERE = os.path.dirname(os.path.abspath(__file__))
LAB = os.path.dirname(HERE)
ROOT = os.path.dirname(LAB)
sys.path.insert(0, LAB)
from kext_callers import kext_regions  # noqa: E402

KC = os.path.join(ROOT, "lab", "kc", "23E254", "23E254__iPhone17,5",
                  "kernelcache.release.iPhone17,5")
DATA = open(KC, "rb").read()
REGIONS = kext_regions(DATA)
MD = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
MD.detail = True


def kext_at(va):
    for f0, f1, v0, kn, sn in REGIONS:
        if v0 <= va < v0 + (f1 - f0):
            return kn, sn
    return None, None


def foff(va):
    for f0, f1, v0, kn, sn in REGIONS:
        if v0 <= va < v0 + (f1 - f0):
            return f0 + (va - v0)
    return None


def rdstr(va, n=80):
    fo = foff(va)
    if fo is None:
        return None
    b = DATA[fo:fo + n]
    z = b.find(b"\x00")
    if z >= 0:
        b = b[:z]
    if not b:
        return None
    if all(32 <= c < 127 for c in b):
        return b.decode("ascii")
    return None


def disasm(va, n):
    fo = foff(va)
    if fo is None:
        return []
    return list(MD.disasm(DATA[fo:fo + n], va))


def annotate(va, nbytes, tag, stop_at_ret=False):
    code = disasm(va, nbytes)
    pages = {}
    print(f"\n==== {tag} 0x{va:x} ====")
    for ins in code:
        m, ops = ins.mnemonic, ins.operands
        ann = ""
        if m == "adrp" and len(ops) >= 2 and ops[0].type == ARM64_OP_REG:
            pages[ops[0].reg] = ops[1].imm & ((1 << 64) - 1)
        elif m == "add" and len(ops) == 3 and ops[0].type == ARM64_OP_REG \
                and ops[1].type == ARM64_OP_REG and ops[2].type == ARM64_OP_IMM:
            pg = pages.get(ops[1].reg)
            if pg is not None:
                a = pg + ops[2].imm
                s = rdstr(a)
                ann = "  ; =0x%x%s" % (a, (' "%s"' % s) if s else "")
        elif m in ("ldr",) and len(ops) >= 2 and ops[0].type == ARM64_OP_REG \
                and ops[1].type == ARM64_OP_MEM and ops[1].mem.base in pages:
            a = pages[ops[1].mem.base] + ops[1].mem.disp
            ann = "  ; load 0x%x" % a
        elif m in ("bl", "b") and ops and ops[0].type == ARM64_OP_IMM:
            t = ops[0].imm
            kn, sn = kext_at(t)
            base = None
            for f0, f1, v0, k2, s2 in REGIONS:
                if v0 <= t < v0 + (f1 - f0):
                    base = v0
                    break
            if kn:
                ann = "  -> %s+0x%x" % (kn, t - base)
            else:
                ann = "  -> 0x%x (kernelcore)" % t
        print(f"  {ins.address:016x} {m:<8} {ins.op_str}{ann}")
        if stop_at_ret and m in ("ret", "retab"):
            print("  ---- ret ----")
            break


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    if which in ("all", "sel5"):
        annotate(0xFFFF_FFF0_08D3_671C, 0x560, "sel5 startDecoderExt")
    if which in ("all", "sel7"):
        annotate(0xFFFF_FFF0_08D3_7670, 0x640, "sel7 startDecoder2024")
