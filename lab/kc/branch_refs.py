#!/usr/bin/env python3
"""branch_refs.py — list direct bl/b sites that target a VA.

Scans __TEXT_EXEC (and __TEXT) word-aligned for ARM64 B/BL encodings whose
sign-extended imm26 resolves to the requested target. Prints caller VA, the
instruction, and the containing function start when LC_FUNCTION_STARTS data is
available through funcstarts.decode.

Usage: branch_refs.py <kernel.decompressed> <target_va> [--fnstarts]
"""
import bisect
import struct
import sys

sys.path.insert(0, "/path/to/sptm-lab/lab/kc")
from va_disasm import segments  # noqa: E402


def scan(path, target):
    data = open(path, "rb").read()
    hits = []
    for vmaddr, fileoff, filesize, name in segments(path):
        if name not in ("__TEXT_EXEC", "__TEXT"):
            continue
        n = filesize // 4
        words = struct.unpack_from("<%dI" % n, data, fileoff)
        for i, w in enumerate(words):
            if (w & 0x7C000000) != 0x14000000:
                continue
            imm = w & 0x03FFFFFF
            if imm & 0x02000000:
                imm -= 0x04000000
            pc = vmaddr + i * 4
            if pc + (imm << 2) == target:
                hits.append((pc, "bl" if (w & 0x80000000) else "b"))
    return hits


def fnstarts(path):
    try:
        sys.path.insert(0, "/path/to/sptm-lab/lab/kc")
        from funcstarts import decode
        from kcfileset import load_kernel
        data, ks = load_kernel(path)
        out = {}
        for name in ks:
            _d, _tb, starts = decode(data, name)
            out[name] = sorted(starts)
        return out
    except Exception:
        return {}


def main():
    path, target = sys.argv[1], int(sys.argv[2], 0)
    starts = fnstarts(path) if "--fnstarts" in sys.argv else {}
    hits = scan(path, target)
    allstarts = sorted({s for v in starts.values() for s in v})
    for pc, mn in hits:
        fn = ""
        if allstarts:
            j = bisect.bisect_right(allstarts, pc) - 1
            if j >= 0:
                fn = " fn=0x%x" % allstarts[j]
        print("0x%016x  %s%s" % (pc, mn, fn))
    print("total %d" % len(hits))


if __name__ == "__main__":
    main()
