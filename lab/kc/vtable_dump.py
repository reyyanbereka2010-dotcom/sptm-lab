#!/usr/bin/env python3
"""Dump a C++ vtable's slots (kernelcache, arm64e, dyld chained fixups).

Answers "what is at slot N of this class?" — the part needed to say whether a
patched function is an OVERRIDE (class-specific, so reachable only through what
this class exposes) or inherited from a base class (generic lifecycle).

Pointer decode: target = base + (word & 0xFFFFFFFF); the high 32 bits are chain
metadata, not part of the address. BASE = first segment vmaddr.

Usage:
  vtable_dump.py <kernel.decompressed> --sym "vtable for X" [--slots 0:120]
                 [--symbols PATH] [--base 0xfffffff007004000]
                 [--diff-sym "vtable for IOUserClient"]
"""
import argparse
import bisect
import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kext_callers import kext_regions                     # noqa: E402

DEFAULT_BASE = 0xFFFF_FFF0_0700_4000


def u64(buf, off):
    return struct.unpack_from("<Q", buf, off)[0]


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kernel")
    ap.add_argument("--sym", required=True)
    ap.add_argument("--diff-sym", help="compare against this vtable symbol")
    ap.add_argument("--slots", default="0:120")
    ap.add_argument("--symbols")
    ap.add_argument("--base", type=lambda x: int(x, 0), default=DEFAULT_BASE)
    args = ap.parse_args(argv)

    sympath = args.symbols
    if sympath is None:
        cand = args.kernel.replace(".decompressed", "") + ".symbols.json"
        if os.path.exists(cand):
            sympath = cand
    raw = json.load(open(sympath))
    syms = sorted((int(a), n) for a, n in raw.items())
    addrs = [a for a, _ in syms]

    data = open(args.kernel, "rb").read()
    regions = kext_regions(data)

    def fo_of(va):
        for f0, f1, v, _k, _s in regions:
            if v <= va < v + (f1 - f0):
                return f0 + (va - v)
        return None

    def label(va):
        i = bisect.bisect_right(addrs, va) - 1
        if i < 0:
            return ""
        d = va - syms[i][0]
        return f"{syms[i][1]}+{d:#x}" if d <= 0x4000 else ""

    def find(name):
        for a, n in syms:
            if n == name:
                return a
        return None

    lo, hi = (int(x, 0) for x in args.slots.split(":"))
    baseva = find(args.sym)
    if baseva is None:
        return print(f"symbol not found: {args.sym!r}") or 1
    dbase = find(args.diff_sym) if args.diff_sym else None
    print(f"class : {args.sym} @ {baseva:#x}")
    if args.diff_sym:
        print(f"base  : {args.diff_sym} @ {dbase:#x}"
              if dbase else f"base  : {args.diff_sym!r} NOT FOUND")
    f = fo_of(baseva)
    if f is None:
        return print("  (vtable VA not inside any known section)") or 1
    df = fo_of(dbase) if dbase else None

    for slot in range(lo, hi):
        tgt = args.base + (u64(data, f + slot * 8) & 0xFFFFFFFF)
        line = f"  slot {slot:4d} (byte {slot * 8:#6x})  {tgt:#x}  {label(tgt)}"
        if df is not None:
            btgt = args.base + (u64(data, df + slot * 8) & 0xFFFFFFFF)
            if btgt != tgt:
                line += f"    OVERRIDE (base has {label(btgt) or hex(btgt)})"
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
