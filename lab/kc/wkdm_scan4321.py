#!/usr/bin/env python3
"""Scan A446 kernel for every instruction that materializes/carries imm 0x4321.

This is the WKDM "dictionary dump" marker seen at the decode site
0xfffffff00a1f1020 (mov w5,#0x4321). Any encoder that emits the marker into a
compressed stream must materialize the same constant, so this finds the
producer side candidates.

Matches: MOVZ/MOVK w/x with imm16 == 0x4321 (any hw shift), plus CMP/SUBS/etc
with 0x4321 (not encodable, but cheap to check), plus literal-pool dwords.
"""
import struct
import sys

KC = sys.argv[1] if len(sys.argv) > 1 else "lab/kc/kernel-24A446.decompressed"
BASE = 0xFFFFFFF007004000
d = open(KC, "rb").read()

movz32 = movk32 = movz64 = movk64 = 0
hits = []
for fo in range(0, len(d) - 4, 4):
    w = struct.unpack_from("<I", d, fo)[0]
    va = fo + BASE
    # MOVZ/MOVK family: [sf][10 100101][hw][imm16][Rd]
    if (w & 0x7F800000) in (0x52800000, 0x72800000):       # 32-bit movz/movk
        imm = (w >> 5) & 0xFFFF
        hw = (w >> 21) & 3
        if imm == 0x4321:
            mn = "movz" if (w & 0x7F800000) == 0x52800000 else "movk"
            hits.append((va, f"{mn} w{w&0x1F}, #0x4321{(', lsl #%d'%(hw*16)) if hw else ''}"))
    if (w & 0x7F800000) in (0xD2800000, 0xF2800000):       # 64-bit movz/movk
        imm = (w >> 5) & 0xFFFF
        hw = (w >> 21) & 3
        if imm == 0x4321:
            mn = "movz" if (w & 0x7F800000) == 0xD2800000 else "movk"
            hits.append((va, f"{mn} x{w&0x1F}, #0x4321{(', lsl #%d'%(hw*16)) if hw else ''}"))

# literal pools: look for the dword 0x00004321 aligned, report surrounding
seen_pool = set()
for fo in range(0, len(d) - 4, 4):
    if struct.unpack_from("<I", d, fo)[0] == 0x4321:
        hits.append((fo + BASE, "dword literal 0x00004321 in data"))

for va, s in hits:
    print(f"{va:#018x}  {s}")
print(f"total {len(hits)} hits")
