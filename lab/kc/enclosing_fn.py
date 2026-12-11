#!/usr/bin/env python3
"""Find the function enclosing a hit VA and its BL callers (whole-file scan).

Avoids '&' entirely so it can be invoked from a guarded shell.
"""
import struct
import sys

KC = "lab/kc/kernel-24A446.decompressed"
BASE = 0xFFFFFFF007004000
hit = int(sys.argv[1], 16) if len(sys.argv) > 1 else 0xFFFFFFF009AE5C48

d = open(KC, "rb").read()
M32 = (1 << 32) - 1

fo = hit - BASE
start = None
for j in range(fo, fo - 0x2000, -4):
    if d[j:j + 4] in (b"\x5f\x24\x03\xd5", b"\x7f\x23\x03\xd5"):
        start = j
        break
print("enclosing fn start:", hex(start + BASE) if start else "not found within 0x2000")

if start is None:
    raise SystemExit(0)

tgt = start + BASE


def callers_of(target):
    out = []
    for i in range(0, len(d) - 4, 4):
        w = struct.unpack_from("<I", d, i)[0]
        if (w >> 26) != 0b100101:
            continue
        imm = w % (1 << 26)
        if imm >= (1 << 25):
            imm -= (1 << 26)
        if (i + BASE) + imm * 4 == target:
            out.append(i + BASE)
    return out


cs = callers_of(tgt)
print(f"BL callers of {tgt:#x}: {len(cs)}")
for c in cs[:12]:
    print(f"   bl from {c:#x}")
