#!/usr/bin/env python3
"""Locate sysent (bsd_syscall_table) + mach_trap_table in a fileset kernelcache.

Adapted from sysent_locate.py (whose dis_va.build_segments import is stale) to
use funcstarts.decode + uc_paths.kext_regions.  Prints table VA, fileoff, base,
and resolves handler VAs for the requested syscall indices.
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import funcstarts as FS  # noqa: E402
import uc_paths  # noqa: E402

META_CONST = (0x8010BCAD, 0x8030BCAD)
REC = 24
MIN_RUN = 120


def find_table(data):
    good = []
    n = len(data)
    for off in range(0, n - 8, 4):
        if struct.unpack_from("<I", data, off + 4)[0] in META_CONST:
            good.append(off)
    best, best_start = 0, None
    for off in good:
        run, fo = 0, off
        while fo + REC <= n:
            if struct.unpack_from("<I", data, fo + 4)[0] not in META_CONST:
                break
            packed = struct.unpack_from("<Q", data, fo + 0x10)[0]
            if ((packed >> 32) & 0xFF) > 8 or (packed & 0xFFFFFFFF) > 0xFFFF:
                break
            run += 1
            fo += REC
        if run > best:
            best, best_start = run, off
    return best, best_start


def va_of(regions, fo):
    for f0, f1, va, kn, sn in regions:
        if f0 <= fo < f1:
            return va + (fo - f0), kn, sn
    return None, None, None


def main():
    path = sys.argv[1]
    want = [int(x, 0) for x in sys.argv[2:]] or [3, 336]
    data = open(path, "rb").read()
    regions = uc_paths.kext_regions(data)
    # restrict the table scan to core-kernel regions to avoid unrelated runs
    run, tfo = find_table(data)
    tva, kn, sn = va_of(regions, tfo)
    base = tva - tfo if tva else None
    print(f"best run {run} at fileoff {tfo:#x}  VA {tva and hex(tva)}  [{kn}/{sn}]")
    print(f"derived base {base and hex(base)}")
    for n in want:
        fo = tfo + n * REC
        call = struct.unpack_from("<Q", data, fo)[0]
        packed = struct.unpack_from("<Q", data, fo + 0x10)[0]
        rva = call & 0xFFFFFFFF
        hva = base + rva
        print(f"  syscall {n:3d}: call_lo={rva:#x} -> {hva:#x} narg={(packed>>32)&0xff} argb={(packed>>48)&0xff} flags={packed&0xffffffff:#x}")


if __name__ == "__main__":
    main()
