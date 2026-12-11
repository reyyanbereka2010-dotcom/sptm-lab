#!/usr/bin/env python3
"""Load a plain Mach-O kernel (KDK `kernel.release.<soc>`) for name-transfer.

Why this exists. The iOS kernelcaches in this lab are *fileset* containers, so
`kernel_func_align.load()` resolves `com.apple.kernel` inside them. The KDK
ships the desktop/development kernel as a plain `MH_EXECUTE` Mach-O instead.
That kernel is built from the same XNU branch as the matching iOS release and
ships a full `.dSYM`, so it is the best available oracle for naming 27.x core
functions. This module extracts, from one Mach-O:

  * the __TEXT vmaddr,
  * every __TEXT_EXEC / __TEXT segment (vmaddr, vmsize, fileoff, filesize),
  * LC_FUNCTION_STARTS as exact function entry VAs,
  * `nm -n` symbol names keyed by VA.

Usage:
  macho_kernel.py <macho> [--syms <nm-output>] [--json OUT] [--limit N]
"""
import argparse
import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from funcstarts import uleb128  # noqa: E402

MH_MAGIC_64 = 0xFEEDFACF
LC_SEGMENT_64 = 0x19
LC_FUNCTION_STARTS = 0x26


def u32(d, o):
    return struct.unpack_from("<I", d, o)[0]


def u64(d, o):
    return struct.unpack_from("<Q", d, o)[0]


def segments(data):
    """Return [(segname, vmaddr, vmsize, fileoff, filesize)] for a Mach-O."""
    ncmds = u32(data, 16)
    off = 32
    out = []
    for _ in range(ncmds):
        cmd, size = u32(data, off), u32(data, off + 4)
        if cmd == LC_SEGMENT_64:
            nm = data[off + 8: off + 24].split(b"\x00")[0].decode()
            vmaddr = u64(data, off + 24)
            vmsize = u64(data, off + 32)
            fo = u64(data, off + 40)
            fsz = u64(data, off + 48)
            out.append((nm, vmaddr, vmsize, fo, fsz))
        off += size
    return out


def text_base(data):
    for nm, vmaddr, _vs, _fo, _fsz in segments(data):
        if nm == "__TEXT":
            return vmaddr
    raise SystemExit("no __TEXT segment")


def funcstarts(data):
    """Decode LC_FUNCTION_STARTS into a sorted list of entry VAs."""
    base = text_base(data)
    ncmds = u32(data, 16)
    off = 32
    fs = None
    for _ in range(ncmds):
        cmd, size = u32(data, off), u32(data, off + 4)
        if cmd == LC_FUNCTION_STARTS:
            fs = (u32(data, off + 8), u32(data, off + 12))
        off += size
    if fs is None:
        raise SystemExit("no LC_FUNCTION_STARTS")
    dataoff, datasize = fs
    starts = []
    cur = 0
    p = dataoff
    end = dataoff + datasize
    while p < end:
        delta, p = uleb128(data, p)
        if delta == 0:
            break
        cur += delta
        starts.append(base + cur)
    return starts


def va_to_off(data, va):
    for nm, vmaddr, vmsize, fo, fsz in segments(data):
        if vmaddr <= va < vmaddr + vmsize:
            return fo + (va - vmaddr)
    return None


def load_syms(path):
    """Parse `nm -n` output -> {va: name}. Keeps the first name per VA."""
    out = {}
    with open(path) as fh:
        for line in fh:
            parts = line.split()
            if len(parts) < 3:
                continue
            try:
                va = int(parts[0], 16)
            except ValueError:
                continue
            nm = parts[2]
            if nm.startswith("_") and va not in out:
                out[va] = nm
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("macho")
    ap.add_argument("--syms", default=None, help="nm -n output for this kernel")
    ap.add_argument("--json", default=None)
    ap.add_argument("--limit", type=int, default=8)
    args = ap.parse_args(argv)

    data = open(args.macho, "rb").read()
    if u32(data, 0) != MH_MAGIC_64:
        raise SystemExit("not MH_MAGIC_64")
    segs = segments(data)
    starts = funcstarts(data)
    print("file: %s" % args.macho)
    print("segments: %d  __TEXT base: %#x  funcs: %d  first %#x  last %#x"
          % (len(segs), text_base(data), len(starts), starts[0], starts[-1]))
    for nm, vm, vs, fo, fsz in segs:
        if nm in ("__TEXT", "__TEXT_EXEC", "__TEXT_BOOT_EXEC"):
            print("  %-18s va=%#x size=%#x fo=%#x fsz=%#x" % (nm, vm, vs, fo, fsz))
    if args.syms:
        syms = load_syms(args.syms)
        hit = sum(1 for s in starts if s in syms)
        print("syms: %d  exact match on funcstarts: %d" % (len(syms), hit))
        for s in starts[:args.limit]:
            print("  %#x %s" % (s, syms.get(s, "?")))
    if args.json:
        json.dump({"starts": starts,
                   "syms": {str(k): v for k, v in load_syms(args.syms).items()},
                   "segments": [{"name": n, "vmaddr": vm, "vmsize": vs,
                                 "fileoff": fo, "filesize": fs}
                                for n, vm, vs, fo, fs in segs]},
                  open(args.json, "w"))
        print("wrote", args.json)


if __name__ == "__main__":
    main()
