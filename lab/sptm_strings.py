#!/usr/bin/env python3
"""Read NUL-terminated strings from an SPTM image by VMA.

Parses the Mach-O section headers to map VM -> file offset, then prints
the C string at each requested VM address.
Usage: sptm_strings.py <image> <vma> [vma ...]
"""
import struct
import sys

def main() -> int:
    path = sys.argv[1]
    addrs = [int(a, 0) for a in sys.argv[2:]]
    buf = open(path, "rb").read()

    (ncmds, _) = struct.unpack_from("<II", buf, 16)
    off = 32
    sections = []  # (addr, size, offset)
    for _ in range(ncmds):
        cmd, cmdsize = struct.unpack_from("<II", buf, off)
        if cmd == 0x19:  # LC_SEGMENT_64
            segname = buf[off + 8:off + 24].rstrip(b"\x00").decode()
            nsects = struct.unpack_from("<I", buf, off + 64)[0]
            soff = off + 72
            for i in range(nsects):
                s = soff + i * 80
                sectname = buf[s:s + 16].rstrip(b"\x00").decode()
                addr, size = struct.unpack_from("<QQ", buf, s + 32)
                fo = struct.unpack_from("<I", buf, s + 48)[0]
                sections.append((segname, sectname, addr, size, fo))
        off += cmdsize

    for want in addrs:
        hit = None
        for (seg, sec, addr, size, fo) in sections:
            if addr <= want < addr + size:
                hit = (seg, sec, addr, size, fo)
                break
        if not hit:
            print(f"{want:#x}: not in any section")
            continue
        _, _, addr, _, fo = hit
        start = fo + (want - addr)
        end = buf.index(b"\x00", start)
        print(f"{want:#x} [{hit[0]},{hit[1]}]: {buf[start:end].decode()!r}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
