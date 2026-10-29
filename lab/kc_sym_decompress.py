#!/usr/bin/env python3
"""Probe/decode the iOS 27.2 kernelcache's encoded symbol region (symoff).

Context [O]: all 257 LC_FILESET_ENTRY kexts share one LC_SYMTAB with
symoff=0x4044000, nsyms=0, stroff=0x40ab420, strsize=1 (see lab/kc_sym.py).
The bytes at symoff are therefore NOT a raw nlist_64 array — the earlier
session note "symbols_format=1 == zlib-compressed" was an UNVERIFIED
assumption and has been retracted.

What was actually tried against the encoded region
[0x4044000, 0x407f729] (all failed — none produce valid nlist/string data):

  - zlib and raw DEFLATE at every byte offset in the first 0x40 bytes,
    and at every BIT alignment (0..7) of the whole region;
  - macOS libcompression via ctypes: ZLIB, RAW_DEFLATE, LZMA, LZ4, LZ4_RAW,
    LZFSE, LZMET (+ a few algorithm-id guesses), skipping 0..15 bytes;
  - bit-reversed and byte-reversed variants of the region.

Statistically the region is NOT high-entropy compressed data: the byte
distribution is strongly bimodal (57% of bytes < 0x40; most frequent values
1, 8, 2, 12, 16, 56, 76, 3, 20, 4, 92, 24, 48, 72, 108 — small even values,
consistent with a tag/payload or delta-coded packed format), so the region
looks like a custom bit- or nibble-packed symbol encoding whose definition
lives in the closed-source iBoot/AMFI kernelcache toolchain. XNU's public
source tree (through the newest tag, xnu-12377.121.6) contains no such
decompressor, so the format cannot be identified from public sources
available to this repo.

This script therefore reports the region's extent and dumps raw bytes for
manual inspection; it deliberately does NOT invent symbols.

Usage:
    python3 lab/kc_sym_decompress.py            # report region + dump
"""
import struct

KC = "lab/kc/kernel.decompressed"
REGION_START = 0x4044000
REGION_END = 0x407F729   # last non-zero byte of the encoded region

data = open(KC, "rb").read()
print(f"kc size: {len(data):#x}")
assert REGION_END < len(data), "region beyond EOF"

# Parse the top-level Mach-O: enumerate ALL load commands.  For
# LC_SEGMENT_64 (0x19) print vm/file ranges and sections.  Goal: show the
# region's position inside __LINKEDIT. (Offsets per <mach-o/loader.h>:
# segment_command_64: segname+16, vmaddr+24, vmsize+32, fileoff+40,
# filesize+48, nsects+64; section_64: size+40 (u64), offset+48 (u32).)

ncmds = struct.unpack_from("<I", data, 16)[0]
print(f"top-level Mach-O: ncmds={ncmds}")
off = 32
linkedit = None
for _ in range(ncmds):
    cmd, size = struct.unpack_from("<II", data, off)
    if cmd == 0x19:  # LC_SEGMENT_64
        segname = data[off + 8: off + 24].rstrip(b"\x00").decode()
        vmaddr, vmsize = struct.unpack_from("<QQ", data, off + 24)
        fileoff, filesize = struct.unpack_from("<QQ", data, off + 40)
        nsects = struct.unpack_from("<I", data, off + 64)[0]
        print(f"  SEG {segname:16s} vm={vmaddr:#x}+{vmsize:#x} "
              f"file={fileoff:#x}+{filesize:#x} nsects={nsects}")
        if segname == "__LINKEDIT":
            linkedit = (fileoff, filesize)
    off += size

if linkedit is None:
    raise SystemExit("no __LINKEDIT?!")

print(f"\n__LINKEDIT: [{linkedit[0]:#x}, {linkedit[0]+linkedit[1]:#x})")
print(f"encoded symbol region: [{REGION_START:#x}, {REGION_END:#x}] "
      f"({REGION_END - REGION_START + 1:#x} bytes)")
print(f"string table: [{0x40ab420:#x}, {0x40AB421:#x}) "
      f"(strsize=1, a single NUL byte)")

# Dump the first bytes of the encoded region for manual inspection.
print("\nregion start hexdump:")
for i in range(0, 0x60, 16):
    b = data[REGION_START + i: REGION_START + i + 16]
    print(f"{REGION_START + i:#010x}  " + " ".join(f"{x:02x}" for x in b))
