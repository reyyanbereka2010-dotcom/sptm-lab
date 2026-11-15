#!/usr/bin/env python3
"""agx_dump.py — dump the raw 8-byte-worded neighborhood of a VA in the
24A446 kernelcache, decoding possible u32 chained-fixup pointers
(decoded = KC_BASE + u32) and printing ASCII runs (name strings).

Usage: agx_dump.py <kernel.decompressed> <va> <before> <after>
"""
import struct
import sys

KC_BASE = 0xFFFFFFF007004000


def off_from_va(data, va):
    ncmds = struct.unpack_from("<I", data, 16)[0]
    o = 32
    for _ in range(ncmds):
        cmd, size = struct.unpack_from("<II", data, o)
        if cmd == 0x19:  # LC_SEGMENT_64
            name = data[o + 8:o + 24].split(b"\0")[0].decode()
            v, vs, fo, fs = struct.unpack_from("<QQQQ", data, o + 24)
            if v <= va < v + vs:
                return fo + (va - v), name
        if cmd == 0x35 | 0x80000000:  # LC_FILESET_ENTRY
            fv, ffo, eid = struct.unpack_from("<QQQ", data, o + 8)
            name = data[o + eid:o + size].split(b"\0")[0].decode()
            r = off_from_va_inner(data, ffo, va)
            if r is not None:
                return r, name
        o += size
    return None, None


def off_from_va_inner(data, base_off, va):
    n2 = struct.unpack_from("<I", data, base_off + 16)[0]
    o = base_off + 32
    for _ in range(n2):
        c2, s2 = struct.unpack_from("<II", data, o)
        if c2 == 0x19:
            name = data[o + 8:o + 24].split(b"\0")[0].decode()
            v, vs, fo, fs = struct.unpack_from("<QQQQ", data, o + 24)
            if v <= va < v + vs:
                return fo + (va - v)
        o += s2
    return None


def main():
    data = open(sys.argv[1], "rb").read()
    va = int(sys.argv[2], 0)
    before = int(sys.argv[3], 0) if len(sys.argv) > 3 else 0x40
    after = int(sys.argv[4], 0) if len(sys.argv) > 4 else 0x80
    start = va - before
    off, seg = off_from_va(data, start)
    print(f"va=0x{va:x} seg={seg} fileoff=0x{off:x}" if off else "not found")
    if off is None:
        # try whole-file raw search for value
        return 1
    for a in range(start, va + after, 8):
        o = off + (a - start)
        if o + 8 > len(data):
            break
        w = struct.unpack_from("<Q", data, o)[0]
        lo = w & 0xFFFFFFFF
        dec_lo = KC_BASE + lo
        hi = (w >> 32) & 0xFFFFFFFF
        dec_hi = KC_BASE + hi
        mark = ""
        if a == va:
            mark = "  <== target"
        print(f"0x{a:x}  {w:016x}   lo=0x{lo:08x}->0x{dec_lo:x}  hi=0x{hi:08x}->0x{dec_hi:x}{mark}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
