#!/usr/bin/env python3
"""Which parser-hit functions are referenced as data pointers (vtable slots,
chained fixups) inside their own kext? A hit not in the direct-call closure and
not referenced by any data word is unreachable except through indirect branches
whose target is loaded from elsewhere (kernel, other kext) - report for triage.

Usage: reachwin_refs.py <kext> <va> [<va> ...]
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
sys.path.insert(0, HERE)
from kext_callers import kext_regions  # noqa: E402

KERNEL = '/path/to/sptm-resources/lab/kc/kernel-24A446.decompressed'
BASE = 0xFFFF_FFF0_0700_4000


def main():
    kname = sys.argv[1]
    targets = {int(x, 16) for x in sys.argv[2:]}
    data = open(KERNEL, 'rb').read()
    regions = kext_regions(data)
    kr = [(f0, f1, va, sn) for f0, f1, va, n, sn in regions if n == kname]
    found = {}
    for f0, f1, va0, sn in kr:
        if sn.startswith('__text') or 'stub' in sn:
            continue
        n = (f1 - f0) // 8
        words = struct.unpack_from(f'<{n}Q', data, f0)
        for i, w in enumerate(words):
            t = BASE + (w & 0xFFFFFFFF) if w else 0
            if t in targets:
                found.setdefault(t, []).append((va0 + i * 8, sn, w))
    for t in sorted(targets):
        if t in found:
            for at, sn, w in found[t][:6]:
                print(f'{t:#x}: ptr @ {at:#x} ({sn}) word {w:#018x}')
        else:
            print(f'{t:#x}: no data pointer in {kname}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
