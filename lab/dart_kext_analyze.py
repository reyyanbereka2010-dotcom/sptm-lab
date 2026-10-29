#!/usr/bin/env python3
"""Analyze the AppleT8110DART kext inside the decompressed kernelcache.

The fileset entries reference the kext by (vmaddr, fileoff) in the FULL
decompressed kernel, and per-kext Mach-O segments' fileoffs are relative to
the full kernel file too. So instead of slicing, we analyze in place:
we walk the kext's own Mach-O header at its fileoff, and resolve section
content via (fileoff-relative) addressing against the full file.

Usage: dart_kext_analyze.py <kernel.decompressed> [kext-name-filter]
"""
import struct
import sys

MH_MAGIC_64 = 0xFEEDFACF


def u32(buf, off):
    return struct.unpack_from("<I", buf, off)[0]


def u64(buf, off):
    return struct.unpack_from("<Q", buf, off)[0]


def find_fileset_entries(data):
    if u32(data, 0) != MH_MAGIC_64:
        raise SystemExit("not a 64-bit LE Mach-O (kernelcache)")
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


def main() -> int:
    path = sys.argv[1]
    name_filter = sys.argv[2] if len(sys.argv) > 2 else "AppleT8110DART"
    data = open(path, "rb").read()

    match = None
    for fo, vm, nm in find_fileset_entries(data):
        if name_filter.lower() in nm.lower():
            match = (fo, vm, nm)
            break
    if match is None:
        raise SystemExit(f"no fileset entry matching {name_filter!r}")
    koff, kvm, kname = match
    print(f"kext {kname}: fileoff={koff:#x} vmaddr={kvm:#x}")

    # Walk the kext's own header in place.
    base = koff
    if u32(data, base) != MH_MAGIC_64:
        raise SystemExit("kext header magic mismatch")
    ncmds = u32(data, base + 16)
    print(f"ncmds={ncmds}")
    off = base + 32
    sections = []  # (segname, sectname, addr, size, fileoff)
    for _ in range(ncmds):
        cmd, size = u32(data, off), u32(data, off + 4)
        if cmd == 0x19:  # LC_SEGMENT_64
            segname = data[off + 8: off + 24].rstrip(b"\x00").decode()
            vmsize, fileoff = u64(data, off + 32), u64(data, off + 40)
            vmaddr, filesize = u64(data, off + 24), u64(data, off + 48)
            # layout: segname(16) vmaddr(8) vmsize(8) fileoff(8) filesize(8)
            # offsets from cmd start: +8 segname, +24 vmaddr, +32 vmsize,
            # +40 fileoff, +48 filesize, +56 nsects(+flags at 64)
            nsects = u32(data, off + 64)
            print(
                f"  seg {segname:<12} vmaddr={vmaddr:#x} vmsize={vmsize:#x} "
                f"fileoff={fileoff:#x} filesize={filesize:#x} nsects={nsects}"
            )
            sect_off = off + 72
            for _ in range(nsects):
                sn = data[sect_off: sect_off + 16].rstrip(b"\x00").decode()
                sect_addr = u64(data, sect_off + 32)
                sect_size = u64(data, sect_off + 40)
                sect_fo = u32(data, sect_off + 48)
                sections.append((segname, sn, sect_addr, sect_size, sect_fo))
                sect_off += 80
        off += size

    print("\nsections:")
    for seg, sn, addr, sz, fo in sections:
        print(f"  {seg:<12} {sn:<16} addr={addr:#x} size={sz:#x} fileoff={fo:#x}")

    # Show the __TEXT/__cstring strings (often contain selector names etc.)
    for seg, sn, addr, sz, fo in sections:
        if sn == "__cstring" and sz:
            blob = data[fo: fo + sz]
            strings = [s.decode("utf-8", "replace") for s in blob.split(b"\x00")
                       if len(s) > 4][:60]
            print(f"\n--- {seg} __cstring ({len(strings)} strings) ---")
            for s in strings:
                print(f"  {s}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
