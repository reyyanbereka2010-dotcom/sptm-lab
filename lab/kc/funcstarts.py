#!/usr/bin/env python3
"""Exact function boundaries from LC_FUNCTION_STARTS (kernelcache kexts).

Why this exists. The kexts here are STRIPPED (no nlist symbols), so tools that
need "which function is this instruction in?" fall back on scanning backwards
for the ARM64e `bti c` prologue. That heuristic is WRONG inside functions:
`bti c` also appears as a branch-target landing pad in the middle of a function,
so the nearest preceding `bti c` is often not a function entry. Anything
attributed that way must be treated as a guess.

The correct source is LC_FUNCTION_STARTS: a ULEB128 delta chain of every
function entry, relative to the __TEXT segment's vmaddr. This tool decodes it so
attribution can be exact.

Usage:
  funcstarts.py <kernel.decompressed> <kext-name> [--check-symbols]
      prints the first/last entries, the total count, and -- with
      --check-symbols -- how many known symbol addresses the decoded list
      contains exactly (a self-check on the decoder).
"""
import argparse
import bisect
import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dart_kext_analyze import find_fileset_entries, u32, u64   # noqa: E402


def uleb128(data, off):
    """Return (value, next_offset)."""
    shift = 0
    val = 0
    while True:
        b = data[off]
        off += 1
        val |= (b & 0x7F) << shift
        if not (b & 0x80):
            return val, off
        shift += 7


def kext_entry(data, name_filter):
    """Resolve a kext fileset entry, preferring an EXACT name match.

    A plain substring match is unsafe: `com.apple.iokit.IOMobileGraphicsFamily`
    is also a prefix of `com.apple.iokit.IOMobileGraphicsFamily-DCP`, which the
    fileset lists FIRST. Substring-only lookup then decodes the wrong kext's
    LC_FUNCTION_STARTS and yields zero starts in the wanted __text range. So
    scan every entry, and only fall back to the first substring hit if no exact
    match exists.
    """
    want = name_filter.lower()
    substring = None
    for fo, vm, nm in find_fileset_entries(data):
        low = nm.lower()
        if low == want:
            return fo, vm, nm
        if substring is None and want in low:
            substring = (fo, vm, nm)
    return substring


def load_commands(data, fo):
    out = []
    off = fo + 32
    for _ in range(u32(data, fo + 16)):
        cmd, size = u32(data, off), u32(data, off + 4)
        out.append((cmd, size, off))
        off += size
    return out


def decode(data, kext_name):
    ent = kext_entry(data, kext_name)
    if ent is None:
        raise SystemExit(f"no fileset entry matching {kext_name!r}")
    fo, vm, nm = ent
    cmds = load_commands(data, fo)

    text_base = None
    for cmd, size, off in cmds:
        if cmd == 0x19:                                  # LC_SEGMENT_64
            seg = data[off + 8: off + 24].rstrip(b"\x00").decode()
            if seg == "__TEXT":
                text_base = u64(data, off + 24)          # seg vmaddr
    fs = [(size, off) for cmd, size, off in cmds if cmd == 0x26]
    if not fs:
        raise SystemExit(f"{nm}: no LC_FUNCTION_STARTS")
    _size, off = fs[0]
    dataoff, datasize = u32(data, off + 8), u32(data, off + 12)

    starts = []
    cur = 0
    p = dataoff
    end = dataoff + datasize
    while p < end:
        delta, p = uleb128(data, p)
        if delta == 0:
            break
        cur += delta
        starts.append(text_base + cur)
    return nm, text_base, starts


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kernel")
    ap.add_argument("kext")
    ap.add_argument("--check-symbols")
    args = ap.parse_args(argv)

    data = open(args.kernel, "rb").read()
    nm, base, starts = decode(data, args.kext)
    print(f"kernel : {args.kernel}")
    print(f"kext   : {nm}")
    print(f"__TEXT segment vmaddr: {base:#x}")
    print(f"function starts      : {len(starts)}")
    if starts:
        print(f"  first {starts[0]:#x}   last {starts[-1]:#x}"
              f"   span {(starts[-1] - starts[0]) / 1024:.1f} KB")
        print(f"  first 8: " + " ".join(f"{a:#x}" for a in starts[:8]))

    sympath = args.check_symbols
    if sympath is None:
        cand = args.kernel.replace(".decompressed", "") + ".symbols.json"
        if os.path.exists(cand):
            sympath = cand
    if sympath and os.path.exists(sympath):
        syms = json.load(open(sympath))
        lo, hi = starts[0], starts[-1]
        named = [int(a) for a in syms if lo <= int(a) <= hi]
        exact = set(starts)
        hit = [a for a in named if a in exact]
        print(f"\nself-check against {sympath}:")
        print(f"  symbols inside the range: {len(named)}")
        print(f"  of those, present in the decoded function-start list: {len(hit)}")
        if named:
            miss = [a for a in named if a not in exact][:5]
            print(f"  sample misses: {[hex(a) for a in miss] or 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
