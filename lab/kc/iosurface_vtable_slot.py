#!/usr/bin/env python3
"""Locate which class vtable holds a given function VA (kernelcache, arm64e).

Why this exists. `lab/kext_callers.py` finds every `bl` to a target, and for the
IOSurface 27.2 patch sites it returns ZERO callers. That is not a bug in the
scan -- it is the answer: those functions are C++ virtual methods, reached
through a vtable slot with `blraa`, never with a direct `bl`. So the way to name
them is to find the vtable that contains their address.

That needs the kernelcache's pointer format. These files are NOT rebased: every
pointer is a dyld chained-fixup entry whose target is in the LOW 32 BITS,
image-relative, with the high 32 bits carrying chain metadata:

    target_va = BASE + (word & 0xFFFFFFFF)      BASE = first segment vmaddr

(`reports/jpeg_userclient_audit_24A446.md` records the same decode, including
the wrong 36-bit variant that poisoned an earlier pass. Do not use 36 bits.)

Usage:
  iosurface_vtable_slot.py <kernel.decompressed> <va> [<va> ...]
      [--symbols PATH] [--base 0xfffffff007004000] [--match NAME]
"""
import argparse
import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kext_callers import kext_regions, u64   # noqa: E402

DEFAULT_BASE = 0xFFFF_FFF0_0700_4000


def fo_of(regions, va):
    for f0, f1, v, _kn, _sn in regions:
        if v <= va < v + (f1 - f0):
            return f0 + (va - v)
    return None


def decode_slot(data, fo, base):
    w = u64(data, fo)
    return base + (w & 0xFFFFFFFF), w


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kernel")
    ap.add_argument("vas", nargs="+", help="function VAs to locate (hex)")
    ap.add_argument("--symbols")
    ap.add_argument("--base", type=lambda x: int(x, 0), default=DEFAULT_BASE)
    ap.add_argument("--match", default="vtable for ",
                    help="symbol-name prefix marking a vtable (default 'vtable for ')")
    ap.add_argument("--scan-slots", type=int, default=512)
    args = ap.parse_args(argv)

    sympath = args.symbols
    if sympath is None:
        base_stem = args.kernel.replace(".decompressed", "")
        for cand in (base_stem + ".symbols.json", args.kernel + ".symbols.json"):
            if os.path.exists(cand):
                sympath = cand
                break
    if not sympath:
        return print("no symbol table found (--symbols)") or 1

    data = open(args.kernel, "rb").read()
    regions = kext_regions(data)
    syms = json.load(open(sympath))
    vt = sorted((int(a), n) for a, n in syms.items() if n.startswith(args.match))
    print(f"kernel : {args.kernel}")
    print(f"symbols: {sympath}")
    print(f"vtables: {len(vt)} symbols starting with {args.match!r}")
    print(f"base   : {args.base:#x} (chained-fixup image base)")

    # sanity-check the decode on one vtable so a wrong --base is caught here
    if vt:
        va0, n0 = vt[0]
        fo0 = fo_of(regions, va0)
        if fo0 is not None:
            print(f"\ndecode check on {n0} @ {va0:#x}:")
            ok = 0
            for i in range(8):
                tgt, raw = decode_slot(data, fo0 + i * 8, args.base)
                inside = any(v <= tgt < v + (f1 - f0)
                             for f0, f1, v, _k, _s in regions)
                ok += 1 if inside else 0
                print(f"  slot {i:3d} raw {raw:#018x} -> {tgt:#x}"
                      f"{'' if inside else '   (outside any section!)'}")
            print(f"  {ok}/8 slots decode inside the image")

    for spec in args.vas:
        tva = int(spec, 16)
        print(f"\n=== target {tva:#x}")
        hits = []
        for a, n in vt:
            f = fo_of(regions, a)
            if f is None:
                continue
            for i in range(args.scan_slots):
                tgt, _raw = decode_slot(data, f + i * 8, args.base)
                if tgt == tva:
                    hits.append((n, a, i))
                    break
        if not hits:
            print("  no vtable slot contains this address in the scanned range")
        for n, a, i in hits:
            print(f"  class   {n}")
            print(f"  vtable  {a:#x}   slot {i}  (byte offset {i * 8:#x})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
