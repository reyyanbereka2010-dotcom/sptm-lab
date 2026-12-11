#!/usr/bin/env python3
"""WHO calls function X, per kernel build (BL scan + caller naming by strings).

Usage: cow_callers.py <kernel> <va> [va ...]
"""
import bisect
import struct
import sys
import os

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import funcstarts  # noqa: E402
from delta_string_fingerprint import KernelStrings  # noqa: E402

BASE = 0xFFFFFFF007004000


def main():
    kc = sys.argv[1]
    targets = [int(a, 0) for a in sys.argv[2:]]
    d = open(kc, "rb").read()
    _, _, starts = funcstarts.decode(d, "com.apple.kernel")
    starts = sorted(starts)
    ks = KernelStrings(kc)
    hits = {t: [] for t in targets}
    for fo in range(0, len(d) - 4, 4):
        w = struct.unpack_from("<I", d, fo)[0]
        if (w >> 26) != 0b100101:
            continue
        imm = w & 0x03FFFFFF
        if imm & (1 << 25):
            imm -= (1 << 26)
        tgt = fo + BASE + imm * 4
        if tgt in hits:
            hits[tgt].append(fo + BASE)
    for t in targets:
        print(f"\ntarget {t:#x}: {len(hits[t])} bl sites")
        for h in hits[t]:
            i = bisect.bisect_right(starts, h) - 1
            o = starts[i] if i >= 0 else None
            strs = ks.fingerprint(o) if o else []
            name = " | ".join(x.replace("\n", " ")[:70] for x in strs[:2]) or "(no strings)"
            print(f"   bl at {h:#x}  in fn {o:#x}  [{name}]")


if __name__ == "__main__":
    main()
