#!/usr/bin/env python3
"""Dump AppleJPEGDriver* symbols and the decoded vtable of
AppleJPEGDriverUserClient; identify externalMethod/getTargetAndMethodForIndex
overrides and, if present, the static method table they reference."""
import os, struct, json, bisect, re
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
BASE = segs[0][1]

def v2f(v):
    for name, va, vs, fo, fs in segs:
        if va <= v < va + fs and fs > 0:
            return fo + (v - va)
    return None

def decode(word):
    if word == 0:
        return 0
    return BASE + (word & 0xFFFFFFFF)

syms = json.load(open(SYM))
syms = {int(k): v for k, v in syms.items()}
print("total symbols:", len(syms))
jp = {a: v for a, v in syms.items() if "AppleJPEG" in v}
for a in sorted(jp):
    print("  %s %s" % (hex(a), jp[a]))

# find 'vtable for AppleJPEGDriverUserClient' and friends
vt = {a: n for a, n in jp.items() if "vtable" in n}
saddrs = sorted(syms)
def nearest(v):
    i = bisect.bisect(saddrs, v)
    if i and 0 <= v - saddrs[i-1] < 0x4000:
        return syms[saddrs[i-1]] + "+0x%x" % (v - saddrs[i-1])
    return None

for a in sorted(vt):
    name = vt[a]
    fo = v2f(a)
    print("\n== %s @ %s (fileoff %s)" % (name, hex(a), hex(fo) if fo else "-"))
    if not fo:
        continue
    for i in range(60):
        w = struct.unpack_from("<Q", f, fo + i*8)[0]
        fn = decode(w)
        nm = nearest(fn)
        print("  vt[%2d] raw=%016x -> %s %s" % (i, w, hex(fn), nm or ""))
