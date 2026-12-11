#!/usr/bin/env python3
"""Robust helpers for the AppleJPEGDriver 23E254 leak-channel retest."""
import os
import sys

import capstone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kext_callers import kext_regions, build_scan  # noqa: E402

KC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                  "kc", "23E254", "23E254__iPhone17,5",
                  "kernelcache.release.iPhone17,5")
DATA = open(KC, "rb").read()
REGS = kext_regions(DATA)
KB = 0xFFFF_FFF0_0700_4000
MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True
MD.skipdata = True
IDX = build_scan(DATA)


def fo(va):
    return va - KB


def kname(va):
    for f0, f1, v0, kn, sn in REGS:
        if v0 <= va < v0 + (f1 - f0):
            return kn
    return None


def dis(va, n):
    f = fo(va)
    return list(MD.disasm(DATA[f:f + n], va))


def fstart(va):
    f = fo(va)
    for d in range(0, 0x2000, 4):
        if f - d < 0:
            break
        if DATA[f - d:f - d + 4] == b"\x7f\x23\x03\xd5":
            return va - d
    return None


def callers(va):
    out = []
    for pc, kind in IDX.get(fo(va), []):
        out.append((pc + KB, kind))
    return out


def rdstr(va, n=120):
    f = fo(va)
    b = DATA[f:f + n]
    z = b.find(b"\x00")
    if z >= 0:
        b = b[:z]
    if b and all(32 <= c < 127 for c in b):
        return b.decode("ascii")
    return None


def dump(va, n, tag="", stop_ret=False):
    print(f"\n==== {tag} {va:#x} ====")
    for i in dis(va, n):
        ann = ""
        if i.mnemonic in ("bl", "b") and i.operands and \
                i.operands[0].type == capstone.arm64.ARM64_OP_IMM:
            t = i.operands[0].imm
            kn = kname(t)
            ann = "  -> %s %s" % ("0x%x" % t, kn or "kernelcore")
        print(f"  {i.address:016x} {i.mnemonic:<8} {i.op_str}{ann}")
        if stop_ret and i.mnemonic in ("ret", "retab"):
            break
