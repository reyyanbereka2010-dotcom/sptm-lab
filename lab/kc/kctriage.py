#!/usr/bin/env python3
"""Whole-image IOExternalMethodDispatch enumerator for the 24A446 kernelcache.

From-scratch pass (no 24B119 delta). For every one of the 256 fileset entries
we resolve its sections, decode LC_FUNCTION_STARTS for exact function
boundaries, and scan every data section for the two dispatch-table layouts:

  IOExternalMethodDispatch     stride 24 : { fn*, scalarIn, structIn, scalarOut, structOut }
  IOExternalMethodDispatch2022 stride 40 : the above + allowAsync, pad, checkEntitlement*

The classic stride was 32 here for a long time. `IOExternalMethodDispatch` is
8 + 4*4 = 24 bytes (8-byte alignment, no tail padding), so an array of them has
stride 0x18; decoding at 0x20 desyncs on the second entry and both under-counts
tables and mis-maps selectors -> handlers. `method_table.py` was corrected to 24
(see `results/iogpufamily_dispatch_0x18_2026-11-15.md` §1); this census tool was
not, so every "app-openable surface is clean" audit fed by its JSON
(`openable_audit.py` / `openable_idxstore.py`) ran on the wrong table inventory.
Fixed here. NB the looser 0x18 scan also admits false positives -- e.g. a
8-byte-spaced function-pointer array (real stride 8) reads as a bogus 0x18
table with a small period (IOSurface `__const` @0x80788e8: period 13). Validate
any *new* table's real stride before auditing it.

An entry is accepted when its first word decodes through the kernel chained-fixup
scheme (target = 0xfffffff007004000 + (word & 0xffffffff)) to a VA inside that
same kext's __text, and the four count fields are small/plausible.  For the 2022
layout we additionally require allowAsync in {0,1} and, when the entitlement
pointer is non-zero, that it decodes inside the kernel image.

Runs are reduced to maximal runs per (section, style) so that a table of N
entries is reported once, not N times.

Output: JSON inventory + a per-kext summary to stdout.

Usage:
  kctriage.py <kernel.decompressed> [--json OUT] [--min-entries N]
"""
import argparse
import json
import os
import struct
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dart_kext_analyze import find_fileset_entries, u32, u64   # noqa: E402
from kext_callers import kext_regions                          # noqa: E402
import funcstarts                                              # noqa: E402

BASE = 0xFFFF_FFF0_0700_4000
IMG_LO, IMG_HI = 0xFFFF_FFF0_0000_0000, 0xFFFF_FFF1_0000_0000
MAX_SCALAR = 0x40
MAX_STRUCT = 0x4000
VAR = 0xFFFFFFFF                       # kIOUCVariableStructureSize


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def u32p(np_arr_i, data, off):
    return u32(data, off)


def scan_section(data, f0, f1, lo, hi, min_entries):
    """Return maximal runs [(style, stride, start_fileoff, length)] in one section."""
    if f1 - f0 < 8 * min_entries:
        return []
    nw = (f1 - f0) // 8
    w = np.frombuffer(data, dtype="<u8", offset=f0, count=nw)
    dec = (BASE + (w & np.uint64(0xFFFFFFFF))).astype(np.uint64)
    # a raw word of 0 decodes to the image base; that is padding, not a handler
    intext = (dec >= lo) & (dec < hi) & (dec != np.uint64(BASE))
    idxs = np.nonzero(intext)[0]

    runs = {"2022": [], "classic": []}
    for i in idxs:
        i = int(i)
        for style, stride in (("2022", 40), ("classic", 24)):
            step = stride // 8
            k = 0
            while i + step * k < nw:
                e = f0 + (i + step * k) * 8
                if e + stride > f1:
                    break
                fnv = int(dec[i + step * k])
                if fnv == BASE or not (lo <= fnv < hi):
                    break
                si, si_sz = u32(data, e + 8), u32(data, e + 12)
                so, so_sz = u32(data, e + 16), u32(data, e + 20)
                # 0xffffffff is kIOUCVariableStructureSize: a legal declared
                # size, not a break.  Rejecting it truncated every table at each
                # variable-size selector (IOSurface's 60-entry table came out as
                # 7 short runs and the app sweep never reached those handlers).
                if si > MAX_SCALAR or so > MAX_SCALAR or \
                   not (si_sz <= MAX_STRUCT or si_sz == VAR) or \
                   not (so_sz <= MAX_STRUCT or so_sz == VAR):
                    break
                if style == "2022":
                    aflag = u32(data, e + 24)
                    if aflag > 1:
                        break
                    ent = u64(data, e + 32)
                    if ent:
                        ep = BASE + (ent & 0xFFFFFFFF)
                        if not (IMG_LO <= ep < IMG_HI):
                            break
                k += 1
            if k >= min_entries:
                runs[style].append((i, k))

    out = []
    for style, stride in (("2022", 40), ("classic", 24)):
        step = stride // 8
        rs = runs[style]
        # drop any run fully contained (in index space) in another run
        rs.sort(key=lambda t: (t[0], -t[1]))
        maximal = []
        for sa, la in rs:
            if any(oa <= sa and (oa + ol * step) >= (sa + la * step)
                   and (oa, ol) != (sa, la) for oa, ol in rs):
                continue
            maximal.append((sa, la))
        uniq = {}
        for sa, la in maximal:
            if sa not in uniq or la > uniq[sa]:
                uniq[sa] = la
        for sa, la in sorted(uniq.items()):
            out.append((style, stride, f0 + sa * 8, la))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("kernel")
    ap.add_argument("--json", default=None)
    ap.add_argument("--min-entries", type=int, default=3)
    ap.add_argument("--require-starts", action="store_true",
                    help="only report entries whose fn is an exact "
                         "LC_FUNCTION_STARTS boundary")
    ap.add_argument("--require-ref", action="store_true",
                    help="only report tables some chained-fixup pointer points at")
    args = ap.parse_args(argv)
    if kcimage is not None:
        kcimage.guard(args.kernel)

    data = open(args.kernel, "rb").read()
    regions = kext_regions(data)

    # global set of chained-fixup pointer targets (from all non-text sections)
    refset = set()
    if args.require_ref:
        for f0, f1, va, kn, sn in regions:
            if sn.endswith("__text") or f1 - f0 < 8:
                continue
            w = np.frombuffer(data, dtype="<u8", offset=f0, count=(f1 - f0) // 8)
            dec = (BASE + (w & np.uint64(0xFFFFFFFF))).astype(np.uint64)
            sel = dec[(dec >= IMG_LO) & (dec < IMG_HI)]
            refset.update(int(x) for x in sel.tolist())

    bykext = {}
    for r in regions:
        bykext.setdefault(r[3], []).append(r)

    entries = list(find_fileset_entries(data))
    results = run_all(data, bykext, entries, args, refset)
    emit(results, args, entries)


def run_all(data, bykext, entries, args, refset):
    results = []
    for fo, vm, name in entries:
        secs = bykext.get(name, [])
        if not secs:
            continue
        text_ranges = [(va, f1 - f0) for f0, f1, va, kn, sn in secs
                       if sn.endswith("__text")]
        if not text_ranges:
            continue
        try:
            _nm, _base, starts = funcstarts.decode(data, name)
        except SystemExit:
            starts = []
        startset = set(starts)
        lo = min(starts) if starts else min(a for a, _ in text_ranges)
        hi = max(a + n for a, n in text_ranges)
        for f0, f1, va, kn, sn in secs:
            if sn.endswith("__text"):
                continue
            for style, stride, soff, length in scan_section(
                    data, f0, f1, lo, hi, args.min_entries):
                tva = va + (soff - f0)
                if args.require_ref and tva not in refset:
                    continue
                tbl = []
                ok = True
                for j in range(length):
                    e = soff + stride * j
                    fn = BASE + (u64(data, e) & 0xFFFFFFFF)
                    if args.require_starts and fn not in startset:
                        ok = False
                        break
                    ent = {"sel": j, "fn": fn,
                           "scalarIn": u32(data, e + 8), "structIn": u32(data, e + 12),
                           "scalarOut": u32(data, e + 16),
                           "structOut": u32(data, e + 20)}
                    if style == "2022":
                        ent["async"] = u32(data, e + 24)
                    tbl.append(ent)
                if ok and tbl:
                    results.append({"kext": name, "style": style, "stride": stride,
                                    "va": tva, "section": sn, "n": len(tbl),
                                    "entries": tbl})
    return results


def emit(results, args, entries):
    per_kext = {}
    handler_set = set()
    for r in results:
        per_kext.setdefault(r["kext"], []).append(r)
        for e in r["entries"]:
            handler_set.add(e["fn"])
    print(f"kernel : {args.kernel}")
    print(f"fileset entries scanned: {len(entries)}")
    print(f"candidate tables : {len(results)}")
    print(f"distinct handlers: {len(handler_set)}")
    print()
    for kn in sorted(per_kext, key=lambda k: (-len(per_kext[k]), k)):
        rs = per_kext[kn]
        nent = sum(r["n"] for r in rs)
        print(f"{kn:58s} tables={len(rs):3d} selectors={nent:4d}")
    if args.json:
        with open(args.json, "w") as f:
            json.dump({"kernel": args.kernel, "tables": results,
                       "per_kext": {k: len(v) for k, v in per_kext.items()}},
                      f, indent=1)
        print(f"\nwrote {args.json}")


if __name__ == "__main__":
    sys.exit(main())
