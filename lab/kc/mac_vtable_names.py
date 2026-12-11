#!/usr/bin/env python3
"""Dump a macOS KDK vtable with nm names for every slot."""
import struct
import sys

sys.path.insert(0, "/path/to/sptm-lab/lab/kc")
from vtable_pair import segs, va_of  # noqa: E402


def main():
    macbin, vt_va, syms = sys.argv[1], int(sys.argv[2], 0), sys.argv[3]
    lo = int(sys.argv[4], 0) if len(sys.argv) > 4 else 0
    hi = int(sys.argv[5], 0) if len(sys.argv) > 5 else 150
    d = open(macbin, "rb").read()
    segs_ = segs(d)
    base = min(s[1] for s in segs_)
    names = {}
    for line in open(syms):
        p = line.split()
        if len(p) >= 3:
            try:
                names.setdefault(int(p[0], 16), p[2])
            except ValueError:
                pass
    fo = va_of(segs_, vt_va)
    for i in range(lo, hi):
        w = struct.unpack_from("<Q", d, fo + 8 * i)[0]
        t = base + (w % 0x100000000)
        nm = names.get(t, "")
        print(f"slot {i:3d} offset {i * 8:#06x} -> {t:#x}  {nm}")


if __name__ == "__main__":
    main()
