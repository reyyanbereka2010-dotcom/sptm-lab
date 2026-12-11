#!/usr/bin/env python3
"""Munger entry check for syscall 336 in both builds + share analysis."""
import json
import struct

BASE = 0xfffffff007004000
A = open("lab/kc/kernel-24A446.decompressed", "rb").read()
B = open(".analysis/27.2.1_24B156/kernel-24B156.decompressed", "rb").read()
tfoA, tfoB = 0xc212d0, 0xc2d3c8

for tag, d, tfo in (("A", A, tfoA), ("B", B, tfoB)):
    rows = []
    for i in range(560):
        q, mg, pk = struct.unpack_from("<QQQ", d, tfo + 24 * i)
        rows.append((i, q, mg, pk))
    mg336 = rows[336][2]
    share = [i for (i, q, mg, pk) in rows if mg == mg336]
    print("%s: entry336 munge=%#018x low32=%#x -> VA=%#x; shared by %d entries (e.g. %s)"
          % (tag, mg336, mg336 & 0xffffffff, BASE + (mg336 & 0xffffffff), len(share), share[:8]))
    # where else do non-zero munges appear; count distinct
    distinct = {}
    for (i, q, mg, pk) in rows:
        if mg:
            distinct[mg & 0xffffffff] = distinct.get(mg & 0xffffffff, 0) + 1
    print("   distinct munge targets in 0..559: %d" % len(distinct))
