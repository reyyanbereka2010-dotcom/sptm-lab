#!/usr/bin/env python3
"""Walk UP the call graph from a VA to whatever an app can reach.

The question this answers: "a function changed between 27.0.1 and 27.2 -- how
would a sandboxed app get to it?" The kexts are stripped, so there are no
symbols to read; the only route is the call graph plus the data references that
hold dispatch tables.

Three facts this tool depends on, each of which is easy to get wrong:

  * `bl` alone is not enough. LLVM emits plain `b` for tail/sibling calls, and
    for these IOSurface methods the ONLY callers are `b` tail calls. A scan that
    looks only for `bl` reports "no callers" and leads you to conclude the
    function is virtual when it is not.
  * Function boundaries must come from LC_FUNCTION_STARTS, not from scanning
    backwards for `bti c`: `bti c` is also a mid-function branch landing pad, so
    the nearest preceding one is frequently NOT a function entry (see
    lab/kc/funcstarts.py).
  * If a thunk has no branch callers, its callers are table entries, so the next
    level up is a POINTER reference found by decoding chained fixups
    (target = base + (word & 0xFFFFFFFF)) in the data sections.

Usage:
  reach.py <kernel.decompressed> <va> [<va> ...] [--depth 4] [--refs]
           [--symbols PATH]
"""
import argparse
import bisect
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dart_kext_analyze import find_fileset_entries, u32   # noqa: E402
from kext_callers import kext_regions, va_of              # noqa: E402
from funcstarts import decode as decode_funcstarts        # noqa: E402

B_OPC, BL_OPC, B_MASK = 0x14000000, 0x94000000, 0xFC000000


class Graph:
    def __init__(self, path, base=0xFFFF_FFF0_0700_4000):
        self.data = open(path, "rb").read()
        self.base = base
        self.regions = kext_regions(self.data)
        self.parents = {}                 # target va -> [(caller va, kind)]
        words = np.frombuffer(self.data[: len(self.data) // 4 * 4], dtype="<u4")
        ops = words & np.uint32(B_MASK)
        sel = np.nonzero((ops == np.uint32(B_OPC)) | (ops == np.uint32(BL_OPC)))[0]
        offs = (sel.astype(np.int64) * 4).tolist()
        raw = words[sel].astype(np.uint32)
        o = (raw & np.uint32(0x03FFFFFF)).astype(np.int64)
        o = np.where(o & 0x02000000, o - 0x04000000, o)
        deltas = (o << 2).tolist()
        self.kinds = {}
        for fo, delta, w in zip(offs, deltas, raw.tolist()):
            pc, kn, sn = va_of(self.regions, fo)
            if pc is None:
                continue
            tgt = pc + delta
            self.parents.setdefault(tgt, []).append((pc, (w & B_MASK) == BL_OPC))
        # exact function starts per kext
        self.starts = {}
        for fo, vm, nm in find_fileset_entries(self.data):
            try:
                _n, _b, st = decode_funcstarts(self.data, nm)
                self.starts[nm] = (st, sorted(st))
            except SystemExit:
                continue

    def fn_of(self, va):
        """(kext, function-start va) or (None, None)."""
        _v, kn, _sn = va_of(self.regions, self._fo(va))
        if kn is None or kn not in self.starts:
            return kn, None
        st, sst = self.starts[kn]
        i = bisect.bisect_right(sst, va) - 1
        return kn, (st[i] if i >= 0 else None)

    def _fo(self, va):
        for f0, f1, v, _k, _s in self.regions:
            if v <= va < v + (f1 - f0):
                return f0 + (va - v)
        return 0

    def data_refs(self, va):
        want = np.uint64((va - self.base) & 0xFFFFFFFF)
        mask = np.uint64(0xFFFFFFFF)
        out = []
        for f0, f1, rva, kn, sn in self.regions:
            if sn.endswith("__text") or f1 - f0 < 8:
                continue
            w = np.frombuffer(self.data, dtype="<u8", offset=f0,
                              count=(f1 - f0) // 8)
            for i in np.nonzero((w & mask) == want)[0].tolist():
                out.append((rva + i * 8, kn, sn))
        return out


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kernel")
    ap.add_argument("vas", nargs="+", help="start VAs (hex)")
    ap.add_argument("--depth", type=int, default=4)
    ap.add_argument("--refs", action="store_true",
                    help="also follow pointer references (use when a level has "
                         "no branch callers: that means the caller is a table)")
    ap.add_argument("--symbols")
    ap.add_argument("--symslack", type=lambda x: int(x, 0), default=0x400)
    args = ap.parse_args(argv)

    sympath = args.symbols
    if sympath is None:
        cand = args.kernel.replace(".decompressed", "") + ".symbols.json"
        if os.path.exists(cand):
            sympath = cand
    syms, addrs = ([], [])
    if sympath and os.path.exists(sympath):
        raw = json.load(open(sympath))
        syms = sorted((int(a), n) for a, n in raw.items())
        addrs = [a for a, _ in syms]

    def label(va):
        i = bisect.bisect_right(addrs, va) - 1
        if i < 0:
            return ""
        nm, delta = syms[i][1], va - syms[i][0]
        return f"   [{nm}+{delta:#x}]" if delta <= args.symslack else ""

    g = Graph(args.kernel)
    print(f"kernel : {args.kernel}")
    print(f"graph  : {len(g.parents)} branch targets, "
          f"{len(g.starts)} kexts with function starts")
    print(f"symbols: {sympath or '(none)'}")

    frontier = []
    for spec in args.vas:
        va = int(spec, 16)
        kn, fn = g.fn_of(va)
        print(f"\n=== start {va:#x}  kext {kn}  function {fn and hex(fn)}")
        frontier.append((va, 0, f"{fn:#x}" if fn else "?"))

    seen = set()
    for depth in range(args.depth):
        nxt = []
        print(f"\n--- level {depth} -> {depth + 1} ---")
        for va, _d, chain in frontier:
            if va in seen:
                continue
            seen.add(va)
            parents = g.parents.get(va, [])
            if not parents and args.refs:
                refs = g.data_refs(va)
                for rva, kn, sn in refs[:6]:
                    print(f"  {va:#x} has no branch callers; ref in {kn} {sn} "
                          f"at {rva:#x}")
                continue
            if not parents:
                print(f"  {va:#x}  NO branch callers "
                      f"(virtual/callback/table-reached — try --refs)")
                continue
            for pc, is_bl in parents:
                kn2, fn2 = g.fn_of(pc)
                tag = "bl" if is_bl else "b "
                print(f"  {va:#x} <- {tag} {pc:#x}  {kn2}  "
                      f"fn {fn2 and hex(fn2)}{label(fn2 or pc)}")
                if fn2 and fn2 not in seen:
                    nxt.append((fn2, depth + 1, chain))
        # dedup the next frontier by function
        ded = {}
        for t in nxt:
            ded[t[0]] = t
        frontier = list(ded.values())
        if not frontier:
            print("  (no further callers)")
            break
    return 0


if __name__ == "__main__":
    sys.exit(main())

