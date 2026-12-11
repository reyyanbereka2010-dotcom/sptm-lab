#!/usr/bin/env python3
"""Find BL call sites to a target vmaddr inside a Mach-O __TEXT."""
import struct, sys
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from dsc_disasm import load_segments

def find_bl(path, targets):
    d, segs = load_segments(path)
    name, vmaddr, vmsize, fileoff, filesize = [s for s in segs if s[0] == '__TEXT'][0]
    hits = []
    for off in range(fileoff, fileoff + filesize - 4, 4):
        w = struct.unpack_from('<I', d, off)[0]
        if (w & 0xFC000000) != 0x94000000:      # BL
            continue
        imm = w & 0x03FFFFFF
        if imm & 0x02000000:
            imm -= 0x04000000
        site = vmaddr + (off - fileoff)
        tgt = site + imm * 4
        if tgt in targets:
            hits.append((site, tgt))
    return hits

if __name__ == '__main__':
    path = sys.argv[1]
    targets = {int(x, 0) for x in sys.argv[2:]}
    for site, tgt in find_bl(path, targets):
        print(f"call @ {site:#x} -> {tgt:#x}")
