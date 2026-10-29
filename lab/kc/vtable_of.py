#!/usr/bin/env python3
"""Attribute a function VA to its vtable slot (kernelcache, arm64e).

`iosurface_vtable_slot.py` scans a fixed number of slots from each `vtable for`
symbol, which can overrun into the NEXT vtable and report a nonsense slot index.
This tool does the inverse and is the authoritative direction: find every
pointer in the image that decodes (chained fixups, target = base +
(word & 0xFFFFFFFF)) to the requested VA, then name the slot by the nearest
PRECEDING vtable symbol. A slot index is only meaningful relative to the vtable
that actually contains the pointer.

Usage:
  vtable_of.py <kernel.decompressed> <va> [<va> ...] [--symbols PATH]
               [--base 0xfffffff007004000] [--max 8]
"""
import argparse
import bisect
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np                                        # noqa: E402
from kext_callers import kext_regions                     # noqa: E402

DEFAULT_BASE = 0xFFFF_FFF0_0700_4000


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kernel")
    ap.add_argument("vas", nargs="+")
    ap.add_argument("--symbols")
    ap.add_argument("--base", type=lambda x: int(x, 0), default=DEFAULT_BASE)
    ap.add_argument("--max", type=int, default=8)
    ap.add_argument("--prefix", default="vtable for ")
    args = ap.parse_args(argv)

    sympath = args.symbols
    if sympath is None:
        cand = args.kernel.replace(".decompressed", "") + ".symbols.json"
        if os.path.exists(cand):
            sympath = cand
    if not sympath or not os.path.exists(sympath):
        print(f"kernel : {args.kernel}")
        print("symbols: (none) — reference addresses only, no slot naming")
        vts, vad = [], []
        allsym, aad = [], []
    else:
        raw = json.load(open(sympath))
        vts = sorted((int(a), n) for a, n in raw.items() if n.startswith(args.prefix))
        vad = [a for a, _ in vts]
        allsym = sorted((int(a), n) for a, n in raw.items())
        aad = [a for a, _ in allsym]
        print(f"kernel : {args.kernel}")
        print(f"symbols: {sympath}   vtables: {len(vts)}   base: {args.base:#x}")

    data = open(args.kernel, "rb").read()
    regions = kext_regions(data)
    mask = np.uint64(0xFFFFFFFF)

    for spec in args.vas:
        va = int(spec, 16)
        want = np.uint64((va - args.base) & 0xFFFFFFFF)
        hits = []
        for f0, f1, rva, kn, sn in regions:
            if sn.endswith("__text") or f1 - f0 < 8:
                continue
            w = np.frombuffer(data, dtype="<u8", offset=f0,
                              count=(f1 - f0) // 8)
            for i in np.nonzero((w & mask) == want)[0].tolist():
                hits.append((rva + i * 8, kn, sn))
        print(f"\n=== {va:#x}   {len(hits)} pointer reference(s)")
        for addr, kn, sn in hits[:args.max]:
            j = bisect.bisect_right(vad, addr) - 1
            if j < 0:
                vt = "(no vtable symbol before it)"
                slot = ""
            else:
                vt = f"{vts[j][1]} @ {vts[j][0]:#x}"
                slot = f"   slot {(addr - vts[j][0]) // 8}"
            k = bisect.bisect_right(aad, addr) - 1
            near = f"{allsym[k][1]}+{addr - allsym[k][0]:#x}" if k >= 0 else "?"
            print(f"  {addr:#x}  in {kn} {sn}")
            print(f"      {vt}{slot}")
            print(f"      nearest symbol before it: {near}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
