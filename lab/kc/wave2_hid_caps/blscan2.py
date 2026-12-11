#!/usr/bin/env python3
"""wave2: whole-image bl/b caller scan for a fileset kernelcache (any build).

Iterates every kext __text section from kcfileset, decodes bl/b opcodes
arithmetically, and reports callers of each target VA.

usage: blscan2.py <image> <target_va> [target_va ...]
"""
import struct, sys, os
LAB = "/path/to/sptm-lab/lab"
sys.path.insert(0, os.path.join(LAB, "kc")); sys.path.insert(0, LAB)
from kcfileset import load_kernel

MASK = 0xFC000000
OPS = {0x94000000: "bl", 0x14000000: "b"}
VA_MASK = (1 << 64) - 1

def main():
    path = sys.argv[1]
    targets = {int(a, 0) & VA_MASK for a in sys.argv[2:]}
    data, ks = load_kernel(path)
    hits = {t: [] for t in targets}
    for k in ks.values():
        for seg, sn, addr, sz, fo in k.sections:
            if "text" not in sn.lower():
                continue
            b = data[fo:fo + sz]
            for i in range(0, len(b) - 3, 4):
                w = struct.unpack_from("<I", b, i)[0]
                op = w & MASK
                if op not in OPS:
                    continue
                imm = w & 0x03FFFFFF
                if imm & 0x02000000:
                    imm -= 0x04000000
                va = (addr + i) & VA_MASK
                tgt = (va + (imm << 2)) & VA_MASK
                if tgt in hits:
                    hits[tgt].append((va, OPS[op], k.name, sn))
    for t in sorted(hits):
        print(f"## {t:#x}: {len(hits[t])} callers")
        for va, mn, kn, sn in sorted(hits[t]):
            print(f"   {va:#x} {mn} [{kn}/{sn}]")

if __name__ == "__main__":
    main()
