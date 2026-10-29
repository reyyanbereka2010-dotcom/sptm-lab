#!/usr/bin/env python3
"""Find a dispatch table by locating an entitlement string it references.

The problem this solves. `lab/kc/method_table.py` finds candidate
IOExternalMethodDispatch2022 tables by *shape*, which cannot distinguish a real
table from a coincidence (and cross-kext pointers are zero-on-disk import binds,
so "nothing references it" does not disprove one either). What is needed is
ground truth.

An IOExternalMethodDispatch2022 entry is 40 bytes:

    +0   fn*                 +24  allowAsync(4)
    +8   scalarIn(4)        +28  pad(4)
    +12  structIn(4)        +32  checkEntitlement(const char*)
    +16  scalarOut(4)
    +20  structOut(4)

So the entitlement string pointer sits at entry+32. Finding the data word that
points at a known entitlement string therefore lands *inside* a real table entry:
back up 32 bytes for the fn, walk back in 40-byte steps for the table start, and
the distance gives the selector index. That chain is independent of shape
guessing and independent of adrp.

Usage:
  entitlement_table.py <kernel.decompressed> <entitlement-substring>
"""
import argparse
import os
import struct
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kext_callers import kext_regions                     # noqa: E402

BASE = 0xFFFF_FFF0_0700_4000
ENTRY = 40
OFF_ENT = 32


def u64(b, o):
    return struct.unpack_from("<Q", b, o)[0]


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kernel")
    ap.add_argument("needle")
    args = ap.parse_args(argv)

    data = open(args.kernel, "rb").read()
    regions = kext_regions(data)

    def fo_of(va):
        for f0, f1, v, _k, _s in regions:
            if v <= va < v + (f1 - f0):
                return f0 + (va - v), _k
        return None, None

    def in_text(va):
        f, kn = fo_of(va)
        if f is None:
            return False
        for f0, f1, v, k, sn in regions:
            if k == kn and sn.endswith("__text") and v <= va < v + (f1 - f0):
                return True
        return False

    # 1. locate the entitlement strings
    hits = []
    needle = args.needle.encode()
    p = data.find(needle)
    while p >= 0:
        hits.append(p)
        p = data.find(needle, p + 1)
    print(f"kernel : {args.kernel}")
    print(f"needle : {args.needle!r}  ({len(hits)} byte match(es))")
    if not hits:
        return 1

    va_targets = set()
    for p in hits:                       # p is a FILE OFFSET, not a VA
        for f0, f1, v, kn, sn in regions:
            if f0 <= p < f1:
                va_targets.add((v + (p - f0), kn))
                break
    if not va_targets:
        print("  (no section covers these string offsets)")
    for va, kn in sorted(va_targets):
        print(f"  string VA {va:#x}  in {kn}")

    # 2. find data words pointing at those VAs
    print("\npointer references (chained-fixup decode):")
    mask = np.uint64(0xFFFFFFFF)
    found = 0
    for f0, f1, rva, kn, sn in regions:
        if sn.endswith("__text") or f1 - f0 < 8:
            continue
        w = np.frombuffer(data, dtype="<u8", offset=f0, count=(f1 - f0) // 8)
        low = (w & mask).astype(np.uint64) + np.uint64(BASE)
        for tgt, _ in va_targets:
            for i in np.nonzero(low == np.uint64(tgt))[0].tolist():
                addr = rva + i * 8
                found += 1
                entry = addr - OFF_ENT
                fn = BASE + (u64(data, fo_of(entry)[0]) & 0xFFFFFFFF) \
                    if fo_of(entry)[0] is not None else 0
                # walk back to the table start
                start = entry
                steps = 0
                while steps < 64:
                    prev = start - ENTRY
                    pf, _ = fo_of(prev)
                    if pf is None:
                        break
                    cand = BASE + (u64(data, pf) & 0xFFFFFFFF)
                    if not in_text(cand):
                        break
                    start = prev
                    steps += 1
                idx = (entry - start) // ENTRY
                print(f"  string {tgt:#x} <- pointer at {addr:#x} ({kn} {sn})")
                print(f"      entry {entry:#x}  fn {fn:#x} (text={in_text(fn)})")
                print(f"      table start {start:#x}  → selector {idx}")
    print(f"\nentries found: {found}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
