#!/usr/bin/env python3
"""wave1_iosurface.py — per-selector audit driver for
IOSurfaceRootUserClient (com.apple.iokit.IOSurface) external methods on the
23E254 iPhone17,5 kernelcache.

Decodes the dispatch2022 table at 0xfffffff0081824b8 (stride 0x28: func@0,
scalarIn@8, structIn@0xc, scalarOut@0x10, structOut@0x14, async@0x18) and, with
--dis, prints every handler body for the input->memory provenance audit.

[INPUT]: kernelcache.release.iPhone17,5 (23E254); kext_callers.kext_regions.
[OUTPUT]: the 64-entry table as {sel, fn, scalarIn/structIn/scalarOut/structOut,
          async}; optional per-handler disassembly.
[POS]: host-only reproduction for root16e/findings/wave1_iosurface_2026-12-04.md.
"""
import os
import struct
import sys

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "lab"))
from kext_callers import kext_regions  # noqa: E402

KC = os.path.join(REPO, "lab", "kc", "23E254", "23E254__iPhone17,5",
                  "kernelcache.release.iPhone17,5")
TABLE = 0xFFFFFFF0081824B8
N = 64
# dyld chained-fixup decode used across the kernelcache: target VA =
# base + low 32 bits of the stored word.
KC_BASE = 0xFFFFFFF007004000

DATA = open(KC, "rb").read()
REGS = kext_regions(DATA)


def foff(va):
    for f0, f1, v0, _kn, _sn in REGS:
        if v0 <= va < v0 + (f1 - f0):
            return f0 + (va - v0)
    return None


def name(va):
    for f0, f1, v0, kn, sn in REGS:
        if v0 <= va < v0 + (f1 - f0):
            return "%s/%s+0x%x" % (kn.split(".")[-1], sn, va - v0)
    return "NOT-IN-IMAGE"


def hx(x):
    return "VAR" if x == 0xFFFFFFFF else hex(x)


def main():
    print("table @ 0x%x (%s)  %d entries" % (TABLE, name(TABLE), N))
    for sel in range(N):
        fo = foff(TABLE + sel * 0x28)
        if fo is None:
            continue
        fn_raw, sIn, stIn, sOut, stOut, async_ = struct.unpack_from("<QIIIII", DATA, fo)
        fn = KC_BASE + (fn_raw & 0xFFFFFFFF)
        print("sel %2d fn 0x%x %-30s scalarIn=%d structIn=%-5s scalarOut=%d "
              "structOut=%-5s async=%d"
              % (sel, fn, name(fn), sIn, hx(stIn), sOut, hx(stOut), async_))

    if "--dis" in sys.argv:
        md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
        md.detail = True
        md.skipdata = True
        for sel in range(N):
            fo = foff(TABLE + sel * 0x28)
            fn = KC_BASE + (struct.unpack_from("<Q", DATA, fo)[0] & 0xFFFFFFFF)
            ho = foff(fn)
            if ho is None:
                continue
            print("==== sel %d handler 0x%x (%s)" % (sel, fn, name(fn)))
            for ins in md.disasm(DATA[ho:ho + 0x100], fn):
                print("  %-7s %s" % (ins.mnemonic, ins.op_str))


if __name__ == "__main__":
    main()
