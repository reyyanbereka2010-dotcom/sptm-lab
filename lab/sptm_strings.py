#!/usr/bin/env python3
"""Read NUL-terminated strings from an SPTM image by VMA.

Parses the Mach-O section headers to map VM -> file offset, then prints
the C string at each requested VM address.
Usage: sptm_strings.py <image> <vma> [vma ...]
"""
import struct
import sys

# Mach-O section_64.flags & SECTION_TYPE
SECTION_TYPE = 0x000000FF
S_ZEROFILL = 0x1
S_GB_ZEROFILL = 0xC
S_THREAD_LOCAL_ZEROFILL = 0x12
ZEROFILL_TYPES = {S_ZEROFILL, S_GB_ZEROFILL, S_THREAD_LOCAL_ZEROFILL}


def main() -> int:
    if len(sys.argv) < 3:
        print(f"usage: {sys.argv[0]} <image> <vma> [vma ...]", file=sys.stderr)
        return 2
    path = sys.argv[1]
    addrs = [int(a, 0) for a in sys.argv[2:]]
    with open(path, "rb") as f:
        buf = f.read()

    (ncmds, _) = struct.unpack_from("<II", buf, 16)
    off = 32
    # (seg, sec, addr, size, file_off, flags)
    sections = []
    for _ in range(ncmds):
        cmd, cmdsize = struct.unpack_from("<II", buf, off)
        if cmd == 0x19:  # LC_SEGMENT_64
            nsects = struct.unpack_from("<I", buf, off + 64)[0]
            soff = off + 72
            for i in range(nsects):
                s = soff + i * 80
                sectname = buf[s:s + 16].rstrip(b"\x00").decode()
                segname = buf[s + 16:s + 32].rstrip(b"\x00").decode()
                addr, size = struct.unpack_from("<QQ", buf, s + 32)
                fo = struct.unpack_from("<I", buf, s + 48)[0]
                flags = struct.unpack_from("<I", buf, s + 64)[0]
                sections.append((segname, sectname, addr, size, fo, flags))
        off += cmdsize

    for want in addrs:
        hit = None
        for (seg, sec, addr, size, fo, flags) in sections:
            if addr <= want < addr + size:
                hit = (seg, sec, addr, size, fo, flags)
                break
        if not hit:
            print(f"{want:#x}: not in any section")
            continue
        seg, sec, addr, size, fo, flags = hit
        if (flags & SECTION_TYPE) in ZEROFILL_TYPES:
            print(f"{want:#x} [{seg},{sec}]: zerofill (no file bytes)")
            continue
        start = fo + (want - addr)
        if start >= len(buf):
            print(f"{want:#x} [{seg},{sec}]: past EOF")
            continue
        end = buf.find(b"\x00", start)
        if end < 0:
            print(f"{want:#x} [{seg},{sec}]: unterminated")
            continue
        text = buf[start:end].decode("utf-8", "backslashreplace")
        print(f"{want:#x} [{seg},{sec}]: {text!r}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
