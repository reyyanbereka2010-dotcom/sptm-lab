#!/usr/bin/env python3
"""Compare an iOS kernelcache vtable against its macOS KDK twin slot-by-slot.

Both are built from the same source headers, so vtable slot order should match;
slot i on the iOS side therefore inherits the KDK name of slot i on the mac
side. Prints: slot index, ios target VA, mac target VA + nlist name (if known).

Usage: vtable_pair.py <ios.bin> <ios_vtable_va> <mac.bin> <mac_vtable_va> <mac_syms.txt> [nsyms]
"""
import struct
import sys


def segs(data, koff=0):
    import os
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from dis_va import build_segments
    out = []
    segl = build_segments(data)
    if segl:
        for sva, eva, sfo, kname, secname in segl:
            out.append((secname, sva, eva - sva, sfo, eva - sva))
        return out
    # thin Mach-O fallback
    ncmds = struct.unpack_from("<I", data, 16)[0]
    off = 32
    for _ in range(ncmds):
        cmd, size = struct.unpack_from("<II", data, off)
        if cmd == 0x19:
            nm = data[off + 8:off + 24].split(b"\0")[0].decode()
            vm, vs, fo, fs = struct.unpack_from("<QQQQ", data, off + 24)
            if fs:
                out.append((nm, vm, vs, fo, fs))
        off += size
    return out


def va_of(seglist, va):
    for nm, vm, vs, fo, fs in seglist:
        if vm <= va < vm + fs:
            return fo + (va - vm)
    return None


def main():
    iosp, ios_va, macp, mac_va, symp = sys.argv[1:6]
    ios_va = int(ios_va, 0)
    mac_va = int(mac_va, 0)
    n = int(sys.argv[6], 0) if len(sys.argv) > 6 else 220
    iosd = open(iosp, "rb").read()
    macd = open(macp, "rb").read()
    iosegs = segs(iosd)
    macsegs = segs(macd)
    ios_base = min(s[1] for s in iosegs)
    mac_base = min(s[1] for s in macsegs)

    # mac names
    names = {}
    for line in open(symp):
        p = line.split()
        if len(p) >= 3:
            try:
                names.setdefault(int(p[0], 16), p[2])
            except ValueError:
                pass

    fo_i = va_of(iosegs, ios_va)
    fo_m = va_of(macsegs, mac_va)
    for i in range(n):
        wi = struct.unpack_from("<Q", iosd, fo_i + 8 * i)[0]
        wm = struct.unpack_from("<Q", macd, fo_m + 8 * i)[0]
        ti = ios_base + (wi & 0xFFFFFFFF)
        tm = mac_base + (wm & 0xFFFFFFFF)
        nmi = names.get(tm, "")
        # short demangle-ish
        print(f"slot {i:3d}  ios {ti:#018x}  mac {tm:#018x}  {nmi}")


if __name__ == "__main__":
    main()
