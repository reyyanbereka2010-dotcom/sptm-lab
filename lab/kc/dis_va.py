#!/usr/bin/env python3
"""Disassemble N instructions at a static (fileset) VA in the kernelcache.

Static VA space = the vmaddr fields as they appear in the on-disk fileset
kernelcache (unslid). Runtime -> static for both kernel and kexts is
`runtime - KC_slide` for kexts; kernel text/exec has an extra text-exec slide.

Usage: dis_va.py <kernel.decompressed> <va> [count] [--back N]
"""
import struct
import sys

import capstone

MH = 0xFEEDFACF
LC_SEGMENT_64 = 0x19


def fileset_entries(data):
    ncmds = struct.unpack_from("<I", data, 16)[0]
    off = 32
    out = []
    for _ in range(ncmds):
        cmd, size = struct.unpack_from("<II", data, off)
        if cmd == 0x80000035:
            vmaddr, fileoff, entry_id = struct.unpack_from("<QQQ", data, off + 8)
            name = data[off + entry_id: off + size].split(b"\x00")[0].decode()
            out.append((fileoff, vmaddr, name))
        off += size
    return out


def segs(data, koff):
    ncmds = struct.unpack_from("<I", data, koff + 16)[0]
    off = koff + 32
    out = []
    for _ in range(ncmds):
        cmd, size = struct.unpack_from("<II", data, off)
        if cmd == LC_SEGMENT_64:
            name = data[off + 8:off + 24].rstrip(b"\x00").decode()
            vmaddr, filesize = struct.unpack_from("<QQ", data, off + 24)
            fileoff = struct.unpack_from("<Q", data, off + 40)[0]
            if filesize:
                out.append((name, vmaddr, fileoff, filesize))
        off += size
    return out


def build_segments(data):
    segl = []
    for koff, vm, nm in fileset_entries(data):
        for name, sva, sfo, ssz in segs(data, koff):
            segl.append((sva, sva + ssz, sfo, nm, name))
    segl.sort()
    return segl


def va2fo(segl, va):
    for sva, eva, sfo, kname, sname in segl:
        if sva <= va < eva:
            return sfo + (va - sva), kname, sname
    return None, None, None


def main():
    path = sys.argv[1]
    va = int(sys.argv[2], 0)
    count = int(sys.argv[3]) if len(sys.argv) > 3 and not sys.argv[3].startswith("-") else 40
    data = open(path, "rb").read()
    segl = build_segments(data)
    fo, kname, sname = va2fo(segl, va)
    if fo is None:
        print(f"VA {va:#x} not in any segment")
        return 1
    print(f"# VA {va:#x} -> fileoff {fo:#x} in {kname}/{sname}")
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
    md.detail = True
    code = data[fo: fo + count * 4]
    for insn in md.disasm(code, va):
        print(f"{insn.address:#018x}:  {insn.mnemonic:8s} {insn.op_str}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
