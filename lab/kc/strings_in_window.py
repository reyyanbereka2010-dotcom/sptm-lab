#!/usr/bin/env python3
"""Resolve adrp/add string references inside a VA window, to identify a function.

prereq: VA -> fileoff is the constant delta 0xfffffff007004000 for this fileset.
"""
import struct
import sys

KC = "lab/kc/kernel-24A446.decompressed"
BASE = 0xFFFFFFF007004000
d = open(KC, "rb").read()

va_lo = int(sys.argv[1], 16)
window = int(sys.argv[2], 16) if len(sys.argv) > 2 else 0x300


def rd(v):
    fo = v - BASE
    return d[fo:fo + 8] if 0 <= fo < len(d) - 8 else None


def cstr(v, maxlen=64):
    fo = v - BASE
    if not (0 <= fo < len(d)):
        return None
    end = d.find(b"\x00", fo, fo + maxlen)
    if end < 0:
        return None
    s = d[fo:end]
    if len(s) < 3 or not all(32 <= c < 127 for c in s):
        return None
    return s.decode()


print(f"--- scanning {va_lo:#x} .. {va_lo+window:#x} for adrp/add string refs ---")
for va in range(va_lo, va_lo + window, 4):
    w = struct.unpack_from("<I", d, va - BASE)[0]
    # ADRP: bits[31]=1, bits[28:24]=10000
    if (w & 0x9F000000) != 0x90000000:
        continue
    rd_reg = w & 0x1F
    immlo = (w >> 29) & 0x3
    immhi = (w >> 5) & 0x7FFFF
    imm = (immhi << 2) | immlo
    if imm & (1 << 20):
        imm -= (1 << 21)
    page = (va & ~0xFFF) + (imm << 12)
    # next instruction: add Xn, Xn, #imm12
    w2 = struct.unpack_from("<I", d, va - BASE + 4)[0]
    if (w2 & 0xFF800000) != 0x91000000:
        continue
    if (w2 & 0x1F) != rd_reg:
        continue
    if ((w2 >> 5) & 0x1F) != rd_reg:
        continue
    off = (w2 >> 10) & 0xFFF
    shift = (w2 >> 22) & 0x3
    if shift == 1:
        off <<= 12
    tgt = page + off
    s = cstr(tgt)
    if s:
        print(f"  {va:#x}: -> {tgt:#x}  \"{s}\"")
