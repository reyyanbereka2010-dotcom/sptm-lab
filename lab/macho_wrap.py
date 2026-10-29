#!/usr/bin/env python3
"""Wrap a raw section from a decompressed arm64e kernelcache into a minimal
Mach-O so llvm-objdump can disassemble it with correct VMAs.

Usage: macho_wrap.py <kernel.decompressed> <fileoff> <size> <vmaddr> <out.macho>
"""
import struct
import sys


def main() -> int:
    path, fileoff, size, vmaddr, out = sys.argv[1:]
    fileoff, size, vmaddr = int(fileoff, 0), int(size, 0), int(vmaddr, 0)
    data = open(path, "rb").read()
    sect = data[fileoff: fileoff + size]

    segname = b"__TEXT"
    sectname = b"__text"
    lc = 5  # one load command
    header_size = 32
    section_size = 80
    cmd_size = 72 + section_size
    off = 0

    def align():
        return

    import io
    buf = io.BytesIO()
    # mach_header_64
    buf.write(struct.pack("<IIIIIIII", 0xFEEDFACF, 0x0100000C, 2, 2, 1, cmd_size, 0, 0))
    # LC_SEGMENT_64
    buf.write(struct.pack("<II", 0x19, cmd_size))
    buf.write(segname + b"\x00" * (16 - len(segname)))
    buf.write(struct.pack("<QQ", vmaddr, size))          # vmaddr, vmsize
    buf.write(struct.pack("<QQ", header_size + cmd_size, size))          # fileoff, filesize
    buf.write(struct.pack("<III", 3, 0, 1))               # maxprot, initprot, nsects
    buf.write(struct.pack("<I", 0))                       # flags
    buf.write(sectname + b"\x00" * (16 - len(sectname)))
    buf.write(segname + b"\x00" * (16 - len(segname)))
    buf.write(struct.pack("<QQ", vmaddr, size))          # addr, size
    buf.write(struct.pack("<II", header_size + cmd_size, 4)) # offset, align
    buf.write(struct.pack("<II", 0, 0))                   # reloff, nreloc
    buf.write(struct.pack("<IIII", 0x80000000, 0, 0, 0))  # flags, r1, r2, r3 (S_ZEROFILL? no: flags=EXEC)
    assert buf.tell() == header_size + cmd_size, buf.tell()
    buf.write(sect)

    with open(out, "wb") as fh:
        fh.write(buf.getvalue())
    print(f"wrote {out}: {len(buf.getvalue())} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
