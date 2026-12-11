#!/usr/bin/env python3
"""Find callers of a target VA in the kernelcache by decoding BL instructions.

BL encoding (A64): bits[31:26] = 0b100101, imm26 = signed word offset.
target = pc + sign_extend(imm26) * 4

Scans every mapped file region so callers living in other kexts are found too.
Fileoff -> VA is a constant delta for this fileset: VA = fileoff + 0xfffffff007004000
(verified across 14 apfs sections + com.apple.kernel + IOSurface).
"""
import struct
import sys

KC = "lab/kc/kernel-24A446.decompressed"
BASE = 0xFFFFFFF007004000

targets = [int(a, 16) for a in sys.argv[1:]] or [0xFFFFFFF00A0D2380]
d = open(KC, "rb").read()

# scan the whole file, 4-byte aligned
hits = {t: [] for t in targets}
for fo in range(0, len(d) - 4, 4):
    w = struct.unpack_from("<I", d, fo)[0]
    if (w >> 26) != 0b100101:          # not BL
        continue
    imm = w & 0x03FFFFFF
    if imm & (1 << 25):                # sign extend 26 -> 64
        imm -= (1 << 26)
    pc = fo + BASE
    tgt = pc + imm * 4
    if tgt in hits:
        hits[tgt].append(pc)

for t, v in hits.items():
    print(f"callers of {t:#x}: {len(v)}")
    for c in v[:20]:
        print(f"   bl from {c:#x}")
