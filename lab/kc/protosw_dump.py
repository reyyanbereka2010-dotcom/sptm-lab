#!/usr/bin/env python3
"""Dump protosw structs and decode their chained-fixup pointers.

For the com.apple.kernel region: target_VA = 0xfffffff007004000 + low32.
Kernel __TEXT_EXEC lives around VA 0xfffffff00a000000-0xfffffff00b000000,
i.e. fixup offsets 0x2ffc000-0x3ffc000 -> those fields are function pointers.
"""
import struct

KC = "lab/kc/kernel-24A446.decompressed"
BASE = 0xFFFFFFF007004000
d = open(KC, "rb").read()

name_ptrs = {"ip": 0xBFCF19, "tcp": 0xBFC199 if False else 0xBFCF99}
# recompute: name-ptr fileoffs found by protosw_find.py
found = {"tcp": 0xBFC180, "udp": 0xBFC130, "ip": 0xBFC090,
         "ip6": 0xC03730, "icmp": 0xBFC0E0, "icmp6": 0xC03780}


def target(q):
    low = q % (1 << 32)
    meta = q >> 32
    return BASE + low if meta else None


for nm, off in found.items():
    print(f"\n=== {nm} (name-ptr at {off:#x}) ===")
    start = off - 0x40
    for j in range(start, start + 0x90, 8):
        q = struct.unpack_from("<Q", d, j)[0]
        if q == 0:
            continue
        t = target(q)
        mark = ""
        if t and 0xFFFFFFF00A000000 <= t < 0xFFFFFFF00B000000:
            mark = "  <-- TEXT (function ptr)"
        rel = j - off
        print(f"  +{rel:#06x}  {q:#018x}  -> {hex(t) if t else '(non-ptr)'}{mark}")
