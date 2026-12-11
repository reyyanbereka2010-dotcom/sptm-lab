#!/usr/bin/env python3
"""Dump 24A446 sy_call table structure: find start/end, pk column stats."""
import struct

d = open("lab/kc/kernel-24A446.decompressed", "rb").read()
BASE = 0xfffffff007004000
TVA = 0xfffffff007c252d0
tfo = TVA - BASE
basefo = TVA - BASE - 0  # unused

# raw context bytes before the table
print("bytes before table start (entry -3..-1):")
for i in (-3, -2, -1):
    fo = tfo + i * 24
    q, m, pk = struct.unpack_from("<QQQ", d, fo)
    print("  idx %3d fo %#x q=%#018x munge=%#018x pk=%#018x" % (i, fo, q, m, pk))
print()

rows = []
idx = 0
while True:
    fo = tfo + idx * 24
    q, m, pk = struct.unpack_from("<QQQ", d, fo)
    if q == 0 and m == 0 and pk == 0:
        break
    rows.append((idx, q, m, pk))
    idx += 1
    if idx > 800:
        break
print("table entries scanned non-zero: %d" % len(rows))

# stats on pk column: layout guess narg=(pk>>32)&0xffff? argb=(pk>>48)? flags low32
defsan = 0
for idx, q, m, pk in rows[:10]:
    print("  idx %3d q=%#018x low32=%#08x munge=%#018x pk=%#018x  a=%d b=%d c=%#x"
          % (idx, q, q & 0xffffffff, m, pk, (pk >> 48) & 0xffff, (pk >> 32) & 0xffff, pk & 0xffffffff))

# how many rows have pk with small a/b, flags<0x1000
a_vals = {}
b_vals = {}
for idx, q, m, pk in rows:
    a = (pk >> 48) & 0xffff
    b = (pk >> 32) & 0xffff
    a_vals[a] = a_vals.get(a, 0) + 1
    b_vals[b] = b_vals.get(b, 0) + 1
print("\nhigh16 (a) histogram:", sorted(a_vals.items())[:25])
print("mid16 (b) histogram:", sorted(b_vals.items())[:25])

# find where entries stop being sane: qword hi32 patterns
odd = [r[0] for r in rows if not ((r[1] >> 63) & 1) and r[1] != 0]
print("\nrows where qword bit63==0 (not auth rebase): %d -> first few %s" % (len(odd), odd[:12]))

# table end: first row where following 3 rows are all zero
zeros = [i for i in range(len(rows)) if rows[i][1] == 0]
first_zeros = zeros[:5]
print("zero-qword rows:", first_zeros)

# print bytes around table end
if first_zeros:
    end_idx = first_zeros[0]
    print("\nlast 4 entries before zero row (%d):" % end_idx)
    for r in rows[end_idx - 4:end_idx]:
        print("  idx %3d q=%#018x munge=%#018x pk=%#018x" % (r[0], r[1], r[2], r[3]))

# Dump pk + q columns as a signature list to a file for cross-build search
import json
sig = [dict(i=r[0], q=r[1], m=r[2], pk=r[3]) for r in rows]
json.dump(sig, open("lab/kc/_tmp_table_a.json", "w"))
print("\n[written lab/kc/_tmp_table_a.json with %d rows]" % len(sig))
