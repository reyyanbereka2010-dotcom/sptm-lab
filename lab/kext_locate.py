#!/usr/bin/env python3
"""Map file offsets in the decompressed kernelcache to their owning kext.

Parses all LC_FILESET_ENTRY kexts, then each kext's own Mach-O header to get
its segments' [fileoff, fileoff+filesize) extents. Prints, for each file
offset given on stdin (or for --locate arguments), which kext/segment
contains it.

Usage: kext_locate.py <kernel.decompressed> <file-offset> [<file-offset>...]
"""
import struct
import sys

MH_MAGIC_64 = 0xFEEDFACF
LC_SEGMENT_64 = 0x19


def u32(buf, off):
    return struct.unpack_from("<I", buf, off)[0]


def u64(buf, off):
    return struct.unpack_from("<Q", buf, off)[0]


def find_fileset_entries(data):
    ncmds = u32(data, 16)
    off = 32
    entries = []
    for _ in range(ncmds):
        cmd, size = u32(data, off), u32(data, off + 4)
        if cmd == 0x80000035:  # LC_FILESET_ENTRY
            vmaddr, fileoff, entry_id = struct.unpack_from("<QQQ", data, off + 8)
            name = data[off + entry_id: off + size].split(b"\x00")[0].decode()
            entries.append((fileoff, vmaddr, name))
        off += size
    return entries


def kext_extents(data, koff):
    """Return [(segname, start, end)] for the kext Mach-O at file offset koff."""
    extents = []
    ncmds = u32(data, koff + 16)
    off = koff + 32
    for _ in range(ncmds):
        cmd, size = u32(data, off), u32(data, off + 4)
        if cmd == LC_SEGMENT_64:
            segname = data[off + 8: off + 24].rstrip(b"\x00").decode()
            fileoff, filesize = u64(data, off + 40), u64(data, off + 48)
            nsects = u32(data, off + 64)
            sect_off = off + 72
            for _ in range(nsects):
                sn = data[sect_off: sect_off + 16].rstrip(b"\x00").decode()
                so = u32(data, sect_off + 48)
                ssz = u64(data, sect_off + 40)
                if so and ssz:
                    extents.append((f"{segname}/{sn}", so, so + ssz))
                sect_off += 80
            if fileoff and filesize:
                extents.append((segname, fileoff, fileoff + filesize))
        off += size
    return extents


def main() -> int:
    path = sys.argv[1]
    needles = [int(a, 0) for a in sys.argv[2:]]
    data = open(path, "rb").read()

    kexts = []
    for fo, vm, nm in find_fileset_entries(data):
        kexts.append((fo, vm, nm, kext_extents(data, fo)))

    for n in needles:
        hits = []
        for fo, vm, nm, extents in kexts:
            for seg, s, e in extents:
                if s <= n < e:
                    hits.append((nm, seg))
        print(f"{n:#x}: {hits if hits else '<unowned>'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
