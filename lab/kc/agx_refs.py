#!/usr/bin/env python3
"""agx_refs.py — whole-kernelcache scan for u32 rebase pointers to a target VA.

Chained-fixup / rebase encoding in the 24A446 kernelcache: a stored 4-byte
word `w` decodes to VA = KC_BASE + w (KC_BASE = 0xfffffff007004000).
This finds *data* references (vtable slots, fn-ptr tables, typeinfo) to a VA.

Usage: agx_refs.py <kernel.decompressed> <va> [<va> ...]
"""
import struct
import sys

KC_BASE = 0xFFFFFFF007004000
LC_SEGMENT_64 = 0x19
LC_FILESET_ENTRY = 0x35 | 0x80000000


def decode(w):
    return (KC_BASE + w) & 0xFFFFFFFFFFFFFFFF


def iter_kexts(data):
    ncmds = struct.unpack_from("<I", data, 16)[0]
    o = 32
    for _ in range(ncmds):
        cmd, size = struct.unpack_from("<II", data, o)
        if cmd == LC_FILESET_ENTRY:
            fv, ffo, eid = struct.unpack_from("<QQQ", data, o + 8)
            name = data[o + eid:o + size].split(b"\0")[0].decode()
            yield name, ffo
        o += size


def segs_of(data, base_off):
    n = struct.unpack_from("<I", data, base_off + 16)[0]
    o = base_off + 32
    out = []
    for _ in range(n):
        c, s = struct.unpack_from("<II", data, o)
        if c == LC_SEGMENT_64:
            sn = data[o + 8:o + 24].split(b"\0")[0].decode()
            v, vs, fo, fs = struct.unpack_from("<QQQQ", data, o + 24)
            out.append((sn, v, vs, fo))
        o += s
    return out


def main():
    data = open(sys.argv[1], "rb").read()
    targets = {int(a, 0) for a in sys.argv[2:]}
    want = {}
    for t in targets:
        w = (t - KC_BASE) & 0xFFFFFFFF
        want[w] = t
    hits = []
    for name, ffo in iter_kexts(data):
        for sn, v, vs, fo in segs_of(data, ffo):
            if sn not in ("__DATA_CONST", "__DATA", "__DATA_DIRTY", "__AUTH_CONST", "__AUTH"):
                continue
            blob = data[fo:fo + vs]
            for i in range(0, len(blob) - 3, 4):
                w = struct.unpack_from("<I", blob, i)[0]
                if w in want:
                    hits.append((name, sn, v + i, want[w]))
    print(f"{len(hits)} refs to {[hex(t) for t in targets]}")
    for name, sn, va, t in hits:
        print(f"  {name:26s} {sn:14s} 0x{va:x} -> 0x{t:x}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
