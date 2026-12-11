#!/usr/bin/env python3
"""wave2: whole-image bl/b caller scan for the flat prelinked kernelcache.

fileoff = VA - 0xfffffff007004000 for the flat (prelinked) release kernelcache.

usage: blscan.py <image> <target_va> [target_va ...]
"""
import struct, sys, os
LAB = "/path/to/sptm-lab/lab"
sys.path.insert(0, os.path.join(LAB, "kc")); sys.path.insert(0, LAB)
from kcfileset import load_kernel

KB = 0xfffffff007004000
MASK = 0xFC000000
OPS = {0x94000000: "bl", 0x14000000: "b"}

def main():
    path = sys.argv[1]
    targets = {int(a, 0) & ((1 << 64) - 1) for a in sys.argv[2:]}
    data = open(path, "rb").read()
    # executable regions from the fileset (va ranges of every __text section)
    _, ks = load_kernel(path)
    exec_ranges = []
    for k in ks.values():
        for seg, sn, addr, sz, fo in k.sections:
            if "text" in sn.lower() or sn in ("__TEXT_EXEC", "__TEXT"):
                exec_ranges.append((addr, addr + sz, k.name, sn))
    def in_exec(va):
        for a, b, kn, sn in exec_ranges:
            if a <= va < b:
                return kn, sn
        return None
    hits = {t: [] for t in targets}
    for o in range(0, len(data) - 3, 4):
        w = struct.unpack_from("<I", data, o)[0]
        op = w & MASK
        if op not in OPS:
            continue
        imm = w & 0x03FFFFFF
        if imm & 0x02000000:
            imm -= 0x04000000
        va = (o + KB) & ((1 << 64) - 1)
        tgt = (va + (imm << 2)) & ((1 << 64) - 1)
        if tgt in hits:
            r = in_exec(va)
            hits[tgt].append((va, OPS[op], r))
    for t in sorted(hits):
        print(f"## {t:#x}: {len(hits[t])} callers")
        for va, mn, r in sorted(hits[t]):
            print(f"   {va:#x} {mn} [{r[0]}/{r[1]}]" if r else f"   {va:#x} {mn} [NOT-IN-EXEC]")

if __name__ == "__main__":
    main()
