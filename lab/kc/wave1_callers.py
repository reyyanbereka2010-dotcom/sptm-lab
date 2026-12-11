#!/usr/bin/env python3
"""Find all bl/b sites (callers) of a target VA in a fileset kernelcache.

Usage: wave1_callers.py <kc> <target_va>
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kernel_func_align as KFA  # noqa: E402
import funcstarts as FS  # noqa: E402

_TXT = (0x94000000, 0x14000000)
_OPM = 0xFC000000
_IMMM = 0x03FFFFFF
_SIGN = 0x02000000
_M64 = (1 << 64) - 1


def main():
    path, tgt = sys.argv[1], int(sys.argv[2], 0)
    data = open(path, "rb").read()
    koff = KFA.fileset_entry(data, "com.apple.kernel")
    vm, vsz, fo, fsz = next(s[1:] for s in KFA.segments(data, koff)
                            if s[0] == "__TEXT_EXEC")
    _n, _b, st = FS.decode(data, "com.apple.kernel")
    import bisect
    stl = sorted(st)
    for off in range(fo, fo + fsz - 3, 4):
        w = struct.unpack_from("<I", data, off)[0]
        if (w & _OPM) not in _TXT:
            continue
        imm = w & _IMMM
        if imm & _SIGN:
            imm -= (_SIGN << 1)
        caller = vm + (off - fo)
        t = (caller + (imm << 2)) & _M64
        if t == tgt:
            j = bisect.bisect_right(stl, caller) - 1
            fn = stl[j] if j >= 0 else None
            print("%#x  %-6s fn=%#x" % (caller, "bl" if (w & _OPM) == 0x94000000 else "b", fn))


if __name__ == "__main__":
    main()
