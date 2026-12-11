#!/usr/bin/env python3
"""Locate the BSD sysent table in 24B156 by cross-build content match.

Anchor: the +0x10 packed column (narg/arg_bytes/flags) sequence from 24A446
is a cross-build invariant for stable syscalls (numbers don't renumber).
Search B for a 24-byte-stride run where u64(t+16+24*i) == A_pk[i].
"""
import json
import struct

A = json.load(open("lab/kc/_tmp_table_a.json"))
A_pk = [r["pk"] for r in A[:558]]
A_q = [r["q"] for r in A[:558]]

d = open(".analysis/27.2.1_24B156/kernel-24B156.decompressed", "rb").read()
print("B size %#x" % len(d))

# distinct pk values with repeats at index>=2 to use as find anchors
from collections import Counter
c = Counter(A_pk)
anchors = [(i, v) for i, v in enumerate(A_pk) if c[v] >= 1 and i >= 2 and v != 0]
print("distinct pk values in first 558: %d" % len(set(A_pk)))

def check_candidate(t, upto=120):
    """Score candidate table start t in B against A pk column."""
    if t < 0 or t + 16 + 24 * upto >= len(d):
        return None, 0
    m = 0
    n = 0
    for i in range(upto):
        if t + 24 * i + 24 > len(d):
            break
        pk = struct.unpack_from("<Q", d, t + 24 * i + 16)[0]
        n += 1
        if pk == A_pk[i]:
            m += 1
    return m, n

# search candidate starts: positions where pk[3] and pk[4] and pk[5] match
v3 = A_pk[3].to_bytes(8, "little")
v4 = A_pk[4].to_bytes(8, "little")
v5 = A_pk[5].to_bytes(8, "little")
t3 = 16 + 24 * 3
t4 = 16 + 24 * 4
t5 = 16 + 24 * 5

pos = []
start = 0
while True:
    p = d.find(v3, start)
    if p < 0:
        break
    pos.append(p)
    start = p + 1
print("occurrences of pk[3] pattern: %d" % len(pos))

cands = []
for p3 in pos:
    t = p3 - t3
    if t < 0:
        continue
    if struct.unpack_from("<Q", d, t + t4)[0] != A_pk[4]:
        continue
    if struct.unpack_from("<Q", d, t + t5)[0] != A_pk[5]:
        continue
    m, n = check_candidate(t, 200)
    cands.append((m, n, t))
    print("cand t=%#x  first6-match, long score %d/%d" % (t, m, n))

cands.sort(reverse=True)
if cands:
    m, n, t = cands[0]
    print("\nBEST: fileoff %#x  pk-match %d/%d" % (t, m, n))
    print("pk mismatches at indices:", [i for i in range(n) if struct.unpack_from("<Q", d, t + 24 * i + 16)[0] != A_pk[i]][:20])
    # Also test q-shape: bit63 set, and munge field
    for i in range(0, 6):
        q, mg, pk = struct.unpack_from("<QQQ", d, t + 24 * i)
        print("  B idx %d: q=%#018x munge=%#018x pk=%#018x  (A pk=%#018x)" % (i, q, mg, pk, A_pk[i]))
else:
    print("no candidates")
