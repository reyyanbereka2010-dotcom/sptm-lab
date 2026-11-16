#!/usr/bin/env python3
import os, struct, json, bisect
KC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kernel-24A446.decompressed")
f = open(KC, "rb").read()
fo = 0xe2b188
print("raw @0xe2b188:", f[fo:fo+64].hex())
# search whole file for the JPEG ctor pointer as u64 LE
ctor = 0xfffffff008c7ba04
pat = struct.pack("<Q", ctor)
idx = 0
hits = []
while True:
    idx = f.find(pat, idx)
    if idx < 0: break
    hits.append(idx)
    idx += 1
print("ctor-ptr occurrences:", len(hits), [hex(h) for h in hits[:10]])
# also as 32-bit? and search for any pointer 0xfffffff008... in data
seg_lo, seg_hi = 0xfffffff007000000, 0xfffffff00b000000
cnt = 0
first = []
for off in range(0xbb8000, 0x110c000, 8):
    w = struct.unpack_from("<Q", f, off)[0]
    if seg_lo <= w < seg_hi:
        cnt += 1
        if len(first) < 5: first.append((hex(off), hex(w)))
print("ptr-like words in DATA_CONST range:", cnt, first)
