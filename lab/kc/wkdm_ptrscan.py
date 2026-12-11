#!/usr/bin/env python3
"""Scan kernel for pointer references (dword low32 fixup form and qword) to VAs.
Also byte-compares A446 vs B119 regions with an explicit VA delta."""
import struct
import sys

BASE = 0xFFFFFFF007004000

def scan_ptrs(path, vaddrs):
    d = open(path, "rb").read()
    print(f"== pointer scan {path}")
    for va in vaddrs:
        low = (va - BASE) & 0xFFFFFFFF
        full = struct.pack("<Q", va)
        locs4 = [fo for fo in range(0, len(d) - 4, 4)
                 if struct.unpack_from("<I", d, fo)[0] == low]
        locs8 = [fo for fo in range(0, len(d) - 8, 8) if d[fo:fo + 8] == full]
        print(f"  {va:#018x}: low32 hits {len(locs4)} {[hex(x+BASE) for x in locs4[:6]]}"
              f" | qword hits {len(locs8)} {[hex(x+BASE) for x in locs8[:6]]}")

def cmp_regions(a_path, b_path, regions, delta):
    a = open(a_path, "rb").read()
    b = open(b_path, "rb").read()
    print(f"== byte compare {a_path} vs {b_path} (B delta {delta:#x})")
    for name, va, ln in regions:
        afo = va - BASE
        bfo = va + delta - BASE
        ba, bb = a[afo:afo + ln], b[bfo:bfo + ln]
        same = ba == bb
        print(f"  {name}: A446@{va:#x} bytes {ba[:12].hex()}...  identical={same}")
        if not same:
            n = sum(1 for x, y in zip(ba, bb) if x != y)
            print(f"    -> {n}/{ln} bytes differ")

if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "ptrs":
        scan_ptrs(sys.argv[2], [int(x, 16) for x in sys.argv[3:]])
    else:
        # regions: name,va,len triples; delta from env-ish arg
        delta = int(sys.argv[4], 16)
        regions = []
        args = sys.argv[5:]
        for i in range(0, len(args), 3):
            regions.append((args[i], int(args[i + 1], 16), int(args[i + 2], 0)))
        cmp_regions(sys.argv[2], sys.argv[3], regions, delta)
