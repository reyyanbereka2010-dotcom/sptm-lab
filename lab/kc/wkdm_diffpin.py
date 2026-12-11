#!/usr/bin/env python3
"""Locate differing bytes in A446 vs B119 regions and disassemble both sides."""
import sys, subprocess

BASE = 0xFFFFFFF007004000

a = open("lab/kc/kernel-24A446.decompressed", "rb").read()
b = open("lab/kc/kernel-24B119.decompressed", "rb").read()

regions = [(0xFFFFFFF00A1F1000, 0x2C0, 0x40000),   # dec v1 full body
           (0xFFFFFFF00A1F1680, 0x2C0, 0x40000)]   # dec v2 full body

for va, ln, delta in regions:
    afo, bfo = va - BASE, va + delta - BASE
    diffs = [i for i in range(ln) if a[afo+i] != b[bfo+i]]
    print(f"### region {va:#x} len {ln:#x}: {len(diffs)} differing bytes")
    # cluster
    clusters = []
    for i in diffs:
        if clusters and i - clusters[-1][-1] <= 8:
            clusters[-1].append(i)
        else:
            clusters.append([i])
    for c in clusters:
        lo, hi = c[0], c[-1]
        print(f"  diff bytes @ VA {va+lo:#x}..{va+hi:#x}")
        print(f"    A446: {a[afo+lo:afo+hi+1].hex()}")
        print(f"    B119: {b[bfo+lo:bfo+hi+1].hex()}")
