#!/usr/bin/env python3
"""Debug: how many text-func pointers exist in data segments, and dump
samples around the JPEG kext const area."""
import os, struct, json, bisect
KC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kernel-24A446.decompressed")
SYM = os.path.realpath(KC) + ".symbols.json"
f = open(KC, "rb").read()
ncmds = struct.unpack_from("<I", f, 16)[0]
segs = []
off = 32
for _ in range(ncmds):
    cmd, cmdsize = struct.unpack_from("<II", f, off)
    if cmd == 0x19:
        name = f[off+8:off+24].rstrip(b"\0").decode()
        vmaddr, vmsize, fileoff, filesize = struct.unpack_from("<QQQQ", f, off+24)
        segs.append((name, vmaddr, vmsize, fileoff, filesize))
    off += cmdsize
syms = {int(k): v for k, v in json.load(open(SYM)).items()}
saddrs = sorted(syms)
exec_seg = [s for s in segs if s[0] == "__TEXT_EXEC"][0]
text_lo, text_hi = exec_seg[1], exec_seg[1] + exec_seg[2]
print("text range", hex(text_lo), hex(text_hi))
# count 8-aligned words in each data segment that point into text
for name, va, vs, fo, fs in segs:
    if name not in ("__DATA_CONST", "__DATA", "__DATA_SPTM"):
        continue
    n = fs // 8
    cnt = 0
    first = []
    for i in range(n):
        w = struct.unpack_from("<Q", f, fo + i*8)[0]
        if text_lo <= w < text_hi:
            cnt += 1
            if len(first) < 3:
                first.append((hex(va + i*8), hex(w)))
    print(name, "text-ptrs:", cnt, first)
# jpeg vtable dump
vt_addr = 18446744005122388360
print("vtable for AppleJPEGDriverUserClient @", hex(vt_addr))
def v2f(v):
    for name, va, vs, fo, fs in segs:
        if va <= v < va + max(vs, fs) and fs > 0:
            return fo + (v - va)
    return None
def nearest(v):
    i = bisect.bisect(saddrs, v)
    if i and 0 <= v - saddrs[i-1] < 0x4000:
        return syms[saddrs[i-1]] + "+0x%x" % (v - saddrs[i-1])
    return None
fo = v2f(vt_addr)
print("fileoff", hex(fo) if fo else None)
if fo:
    for i in range(120):
        w = struct.unpack_from("<Q", f, fo + i*8)[0]
        nm = nearest(w) if text_lo <= w < text_hi else None
        print("  vt[%3d] %s %s" % (i, hex(w), nm or ""))
