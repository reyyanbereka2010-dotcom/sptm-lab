#!/usr/bin/env python3
"""Decode the AppleJPEGDriver 2022 dispatch table on 23E254 (iPhone17,5).

[INPUT]: flat kernelcache.release.iPhone17,5; kext_regions/va_of from
         lab/kext_callers.py.
[OUTPUT]: prints the JPEG __const region, the recovered
          IOExternalMethodDispatch2022 table (10 x 0x28), and every
          per-selector thunk + handler VA.
[POS]: host-side static decode; no device interaction.
"""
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


def fixup(word):
    """23E254 chained-fixup decode: low 32 bits hold the file offset."""
    return KB + (word & 0xFFFFFFFF)


TEXT_LO = TEXT_HI = None
for fo0, fo1, va, kn, sn in regions:
    if "JPEG" in kn and sn.endswith("__text"):
        TEXT_LO, TEXT_HI = fo0, fo1

CONST_LO = CONST_HI = None
for fo0, fo1, va, kn, sn in regions:
    if "JPEG" in kn and sn == "__const" and fo1 - fo0 > 0x2000:
        CONST_LO, CONST_HI = fo0, fo1


def txt(word):
    t = word & 0xFFFFFFFF
    return TEXT_LO <= t < TEXT_HI


def find_tables():
    out = []
    lo, hi = CONST_LO, CONST_HI
    for e in range(lo, hi - 0x28 * 10, 8):
        n = 0
        for i in range(10):
            w = struct.unpack_from("<Q", data, e + i * 0x28)[0]
            if txt(w):
                n += 1
        if n >= 9:
            out.append(e)
    return out


def dump(e):
    print(f"\n== table @ fo=0x{e:x} va=0x{va_of(regions,e)[0]:x} ==")
    print(f"{'sel':>3} {'handler':>20} {'sc':>3} {'sin':>6} {'sc2':>3} "
          f"{'sout':>6} {'asyn':>4} {'ent':>18}")
    for i in range(10):
        b = e + i * 0x28
        fn = fixup(struct.unpack_from("<Q", data, b)[0])
        si = struct.unpack_from("<I", data, b + 8)[0]
        sin = struct.unpack_from("<I", data, b + 0xC)[0]
        so = struct.unpack_from("<I", data, b + 0x10)[0]
        sout = struct.unpack_from("<I", data, b + 0x14)[0]
        asyn = data[b + 0x18]
        ent = struct.unpack_from("<Q", data, b + 0x20)[0]
        print(f"{i:>3} 0x{fn:016x} {si:>3} {sin:>6} {so:>3} {sout:>6} "
              f"{asyn:>4} 0x{ent:016x}")


if __name__ == "__main__":
    print(f"jpeg __text fo 0x{TEXT_LO:x}..0x{TEXT_HI:x}")
    print(f"jpeg __const fo 0x{CONST_LO:x}..0x{CONST_HI:x}")
    tabs = find_tables()
    print(f"candidate tables: {[hex(t) for t in tabs]}")
    for t in tabs:
        dump(t)
