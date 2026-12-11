#!/usr/bin/env python3
"""Scan all 'vtable for X' symbols in a kernelcache symbol table and report
which vtable contains a target VA, and at which slot index."""
import json
import struct
import sys

sys.path.insert(0, "/path/to/sptm-lab/lab/kc")
from vtable_pair import segs, va_of  # noqa: E402


def main():
    kern, symjson = sys.argv[1], sys.argv[2]
    targets = {int(a, 0): hex(int(a, 0)) for a in sys.argv[3:]}
    d = open(kern, "rb").read()
    segs_ = segs(d)
    base = min(s[1] for s in segs_)
    syms = json.load(open(symjson))
    vtabs = []
    for a, n in syms.items():
        if n.startswith("vtable for "):
            vtabs.append((int(a), n))
    print(f"{len(vtabs)} vtables")
    for vt, name in sorted(vtabs):
        fo = va_of(segs_, vt)
        if fo is None:
            continue
        for i in range(160):
            w = struct.unpack_from("<Q", d, fo + 8 * i)[0]
            t = base + (w % 0x100000000)
            if t in targets:
                print(f"{name}  slot {i} (offset {i * 8:#x}) -> {t:#x}")


if __name__ == "__main__":
    main()
