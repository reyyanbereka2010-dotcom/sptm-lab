#!/usr/bin/env python3
"""Locate the BSD sysent table in ANY decompressed kernelcache, without symbols,
and resolve syscall -> handler.

Why this exists: resolving a syscall to its handler is normally done by reading
the table at a VA copied from the lab notes (0xfffffff007c252d0). That VA is
per-build, so on a second build the "same" read silently returns garbage -- and a
handler resolved from garbage produces confident nonsense.

Layout (verified empirically on 24A446, where syscall 3 resolves to the known
read handler and 336 to proc_info):

    +0x00  sy_call        chained-fixup ptr: hi32 = metadata constant, lo32 = text offset
    +0x08  sy_arg_munge   chained-fixup ptr, or 0 when the syscall has no munge
    +0x10  packed         flags (bits 0..31) | narg (bits 32..39) | arg_bytes (bits 48..55)

SIGNATURE -- what actually works:
  * the sy_call hi32 is a CONSTANT per build and identical across builds:
    0x8010bcad when a munge pointer is present, 0x8030bcad when it is not. Do NOT
    test "hi32 >= 0x80000000": rebase chains satisfy that too, and a chain of
    33 records was mistaken for the table on 24B119.
  * narg <= 8 and flags <= 0xffff at +0x10.
  * a real table is 500+ consecutive stride-24 records; require >= 120.

Two traps that produced wrong answers while writing this, both worth keeping:
  1. Guessing the packed layout. narg is bits 32..39, NOT 48..55, and bits 48..55
     is not narg*8 (proc_info: narg 6, that field 0x1c). Derive fields from a
     record whose syscall you already know, never from the docs.
  2. Deriving the image base as "the first __TEXT segment". A fileset lists many
     images; the wrong pick shifts every handler by a constant (a wrong-base run
     gave handlers 0x8000 too high and looked perfectly plausible). Derive it as
     table_VA - table_fileoff instead, which is exact by construction.

Usage:
  sysent_locate.py <kernel.decompressed> [syscall ...]
  sysent_locate.py kernel-24B119.decompressed 336 105
"""
import struct
import sys
import os

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)
from dis_va import build_segments  # noqa: E402

REC = 24
MIN_RUN = 120
META_CONST = (0x8010bcad, 0x8030bcad)   # chained-fixup metadata for sy_call


def find_table(data):
    """Longest stride-24 run of records carrying the fixup metadata constant."""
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


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    path = sys.argv[1]
    want = [int(x, 0) for x in sys.argv[2:]] or [336]
    data = open(path, "rb").read()
    segl = build_segments(data)
    run, tfo = find_table(data)
    if not tfo or run < MIN_RUN:
        print(f"no sysent table found (best run {run} records at {tfo})")
        return 1
    # table VA from the segment map; the image base is then exact by construction
    tva = None
    for sva, eva, sfo, nm, name in segl:
        if sfo <= tfo < sfo + (eva - sva):
            tva = sva + (tfo - sfo)
    if tva is None:
        print("table fileoff is not inside any mapped segment")
        return 1
    base = tva - tfo
    print(f"kernel base          : {base:#018x}   (derived as table VA - fileoff)")
    print(f"sysent table         : VA {tva:#018x}  fileoff {tfo:#x}")
    print(f"consecutive records  : {run}")
    for n in want:
        fo = tfo + n * REC
        if fo + REC > len(data):
            print(f"  syscall {n}: out of table range")
            continue
        call = struct.unpack_from("<Q", data, fo)[0]
        packed = struct.unpack_from("<Q", data, fo + 0x10)[0]
        narg = (packed >> 32) & 0xff
        argbytes = (packed >> 48) & 0xff
        flags = packed & 0xffffffff
        hva = base + (call & 0xffffffff)
        print(f"  syscall {n:3d}: handler {hva:#018x}  narg={narg} arg_bytes={argbytes} flags={flags}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
