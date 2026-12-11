#!/usr/bin/env python3
"""Disassemble a VM address range inside a Mach-O (extracted dylib).

Usage: dsc_disasm.py <macho> <start_vmaddr> [end_vmaddr] [--count N]
Addresses are the *unslipped* vmaddrs from the dyld shared cache, so they
match `nm`/`ipsw dyld disass` output and are independent of any boot slide.
"""
import sys, struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

def load_segments(path):
    d = open(path, 'rb').read()
    magic, cputype, cpusub, ftype, ncmds, sizeofcmds, flags, res = \
        struct.unpack_from('<IiiIIIII', d, 0)
    assert magic == 0xfeedfacf, hex(magic)
    segs = []
    off = 32
    for _ in range(ncmds):
        cmd, cmdsize = struct.unpack_from('<II', d, off)
        if cmd == 0x19:  # LC_SEGMENT_64
            name = d[off+8:off+24].rstrip(b'\0').decode()
            vmaddr, vmsize, fileoff, filesize = struct.unpack_from('<QQQQ', d, off+24)
            segs.append((name, vmaddr, vmsize, fileoff, filesize))
        off += cmdsize
    return d, segs

def vm2off(segs, v):
    for name, vmaddr, vmsize, fileoff, filesize in segs:
        if vmaddr <= v < vmaddr + max(vmsize, filesize):
            return fileoff + (v - vmaddr)
    return None

def main():
    path = sys.argv[1]
    start = int(sys.argv[2], 0)
    end = int(sys.argv[3], 0) if len(sys.argv) > 3 and not sys.argv[3].startswith('--') else None
    count = None
    if '--count' in sys.argv:
        count = int(sys.argv[sys.argv.index('--count') + 1], 0)

    d, segs = load_segments(path)
    off = vm2off(segs, start)
    if off is None:
        sys.exit(f"vmaddr {start:#x} not in any segment")
    if count is None:
        if end is None:
            end = start + 0x200
        count = max(1, (end - start) // 4)
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    print(f"; file={path}")
    print(f"; {start:#x} .. {start + count*4:#x}")
    for ins in md.disasm(d[off:off + count*4], start):
        b = ins.bytes.hex()
        print(f"0x{ins.address:x}:  {b:<10} {ins.mnemonic}\t{ins.op_str}")

if __name__ == '__main__':
    main()
