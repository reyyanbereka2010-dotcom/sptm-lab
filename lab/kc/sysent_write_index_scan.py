#!/usr/bin/env python3
"""sysent_write_index_scan.py — user-index stores at the BSD syscall surface.

[INPUT]: depends on indirect_calls.Image/segments (fileset __TEXT_EXEC map and
         the com.apple.kernel chained-fixup slot decode), double_fetch.control_va
         (the argument-seeded store tracker that flags a store whose destination
         index came from a user-fetched register), and a KDK name chain
         (VA->symbol JSON) for labelling handlers.
[OUTPUT]: locates the sysent table by its chained-fixup metadata signature
          (0x8010bcad / 0x8030bcad, run >= 120 stride-24 records), derives the
          image base as table_VA - table_fileoff, decodes every unique sy_call
          handler, and runs the argument-taint store tracker on each handler.
          Emits every store whose destination index survived a seed without a
          dominating compare -- the ARMPMU-shaped caller-addressed kernel store.
[POS]: this is the sysent half of the wave-1 write-surface sweep. It mirrors
       syscall_index_scan.py but takes its table location from the on-disk
       signature and its image base from the segment map, so it runs on any
       build (no per-build symbols JSON) and on the 23E254 iPhone17,5 fileset.

Usage:
  sysent_write_index_scan.py <kernelcache> [--names JSON] [--json OUT] [--top N]
"""
import argparse
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import double_fetch as DF          # noqa: E402
import indirect_calls as IC        # noqa: E402

REC = 24
MIN_RUN = 120
META_CONST = (0x8010bcad, 0x8030bcad)
DEFAULT_NAMES = ("/private/var/folders/pk/svbtr4r914q3cry634c3p_v80000gn/"
                 "T/opencode/namechain/names_chain.json")


def find_table(data):
    good = set()
    n = len(data)
    for off in range(0, n - 8, 4):
        if struct.unpack_from("<I", data, off + 4)[0] in META_CONST:
            good.add(off)
    best, best_start = 0, None
    for off in good:
        run, fo = 0, off
        while fo + REC <= n:
            if struct.unpack_from("<I", data, fo + 4)[0] not in META_CONST:
                break
            packed = struct.unpack_from("<Q", data, fo + 0x10)[0]
            if ((packed >> 32) & 0xff) > 8 or (packed & 0xffffffff) > 0xffff:
                break
            run += 1
            fo += REC
        if run > best:
            best, best_start = run, off
    return best, best_start


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kernel")
    ap.add_argument("--names", default=DEFAULT_NAMES)
    ap.add_argument("--json", default=None)
    ap.add_argument("--top", type=int, default=40)
    args = ap.parse_args(argv)

    img = IC.Image(args.kernel)
    data = img.data
    run, tfo = find_table(data)
    if not tfo or run < MIN_RUN:
        print("no sysent table (best run %d)" % run)
        return 1
    # table VA from the com.apple.kernel segment map; base exact by construction
    tva = None
    for seg, vm, fo, fs, _s in img.ksegs:
        if fo <= tfo < fo + fs:
            tva = vm + (tfo - fo)
    if tva is None:
        print("table fileoff not in any com.apple.kernel segment")
        return 1
    base = tva - tfo

    names = {}
    if os.path.exists(args.names):
        names = {int(k, 0): v for k, v in json.load(open(args.names)).items()}

    # decode unique handlers + keep the syscall numbers that reach each
    by_handler = {}
    for n in range(run):
        fo = tfo + n * REC
        call = struct.unpack_from("<Q", data, fo)[0]
        packed = struct.unpack_from("<Q", data, fo + 0x10)[0]
        hva = base + (call & 0xffffffff)
        by_handler.setdefault(hva, []).append((n, (packed >> 32) & 0xff))

    print("kernel base   : %#018x  (table VA - fileoff)" % base)
    print("sysent table  : VA %#018x  fileoff %#x  records %d" % (tva, tfo, run))
    print("unique handlers: %d" % len(by_handler))

    hits, scanned = [], 0
    for hva in sorted(by_handler):
        entry, hh = DF.control_va(img, hva)
        scanned += 1
        for store, mnem, ops, validated in hh:
            hits.append(dict(handler=hex(hva), name=names.get(hva, ""),
                             syscalls=[s for s, _a in by_handler[hva]],
                             store=store, ins=ops, validated=validated))

    unval = [h for h in hits if not h["validated"]]
    print("\nhandlers scanned : %d" % scanned)
    print("index-store sites: %d  (unvalidated: %d)" % (len(hits), len(unval)))
    print("\n== UNVALIDATED user-index stores ==")
    for h in unval[:args.top]:
        print("  %-14s %-34s %s  [sy %s]"
              % (h["name"][:34] or h["handler"], h["handler"], h["ins"],
                 ",".join(str(s) for s in h["syscalls"][:6])))
    if not unval:
        print("  (none)")

    if args.json:
        os.makedirs(os.path.dirname(args.json), exist_ok=True)
        json.dump(dict(base=hex(base), table_va=hex(tva), records=run,
                       handlers=[hex(h) for h in by_handler],
                       hits=hits), open(args.json, "w"), indent=1)
        print("\n[wrote %s]" % args.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
