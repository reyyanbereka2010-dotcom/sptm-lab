#!/usr/bin/env python3
"""True enclosing function via LC_FUNCTION_STARTS (not bti scanning), plus BL callers.

Usage: enclosing_fn2.py <hit-va> [kext-name-hint]
"""
import struct
import sys

sys.path.insert(0, ".")
sys.path.insert(0, "lab")
from lab.kext_callers import kext_regions
from lab.kc.funcstarts import decode as funcstarts_decode

KC = "lab/kc/kernel-24A446.decompressed"
BASE = 0xFFFFFFF007004000
hit = int(sys.argv[1], 16)

d = open(KC, "rb").read()

# which kext/section holds the hit
owner = None
for fo0, fo1, va, name, sec in kext_regions(d):
    if va <= hit < va + (fo1 - fo0):
        owner = name
        break
print("hit owner kext:", owner)

starts = []
try:
    _n, _tb, starts = funcstarts_decode(d, owner)
except SystemExit as e:
    print("no function starts:", e)

cand = [s for s in starts if s <= hit]
fn = max(cand) if cand else None
print("true enclosing function:", hex(fn) if fn else "unknown")
if fn:
    print("  offset of hit within fn:", hex(hit - fn))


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


if fn:
    cs = callers_of(fn)
    print(f"BL callers of {fn:#x}: {len(cs)}")
    for c in cs[:12]:
        print(f"   bl from {c:#x}")
