#!/usr/bin/env python3
"""Locate the AppleJPEGDriver 2022 dispatch table on 23E254 by data shape."""
import os
import struct
import sys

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
jpeg = [r for r in regions if "JPEG" in r[3]]
text_lo, text_hi = None, None
for fo0, fo1, va, kn, sn in jpeg:
    if sn.endswith("__text"):
        text_lo, text_hi = va, va + (fo1 - fo0)

def txt(va):
    return text_lo is not None and text_lo <= va < text_hi

def fixup(word):
    return KB + (word & ((1 << 43) - 1))

# search for 10 x 0x28 entries, each fn decodes into JPEG __text
hits = []
for fo0, fo1, va, kn, sn in jpeg:
    if not any(s in sn for s in ("__const", "__data", "__DATA")):
        continue
    for e in range(fo0, fo1 - 0x28 * 10, 8):
        ok = 0
        fns = []
        for i in range(10):
            w = struct.unpack_from("<Q", data, e + i * 0x28)[0]
            t = fixup(w)
            if txt(t):
                ok += 1
                fns.append(t)
        if ok >= 8:
            hits.append((e, va_of(regions, e)[0], kn, sn, fns))

for e, tva, kn, sn, fns in hits:
    print(f"TABLE fo=0x{e:x} va=0x{tva:x} in {kn}/{sn}  ({len(fns)} text fns)")
    for i, t in enumerate(fns):
        print(f"    [{i}] 0x{t:x}")
