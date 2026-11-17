#!/usr/bin/env python3
"""Find indirect call sites through a given C++ vtable byte offset.

When a patched function turns out to be a virtual override (see
lab/kc/vtable_of.py + lab/kc/vtable_dump.py), it has no branch callers, so the
call graph goes dead exactly where you need it. The way forward is the dispatch
mechanism itself: find code that loads the vtable slot and branches through it.

For an object whose vptr is at [obj+0], "call virtual at slot N" compiles to a
load from [vptr + N*8] followed (usually within a few instructions) by an
indirect branch. So the search is: a load at the target offset, then an indirect
branch nearby.

Indirect branches matched (register forms):
  br     0xd61f0000   blr    0xd63f0000
  braa   0xd71f0800   blraa  0xd73f0800      (mask 0xfffffc1f)

Usage:
  vslot_callers.py <kernel.decompressed> <byte-offset hex> [--kext NAME|ALL]
                   [--window 8] [--max 40]
"""
import argparse
import bisect
import os
import sys

import capstone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from arm64_sweep import disasm_all  # noqa: E402

from dart_kext_analyze import find_fileset_entries          # noqa: E402
from kext_callers import kext_regions, va_of                # noqa: E402
from kext_func_diff import get_section, kext_sections       # noqa: E402
from funcstarts import decode as decode_funcstarts          # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
INDIRECT = {0xD61F0000, 0xD63F0000, 0xD71F0800, 0xD73F0800}
IND_MASK = 0xFFFFFC1F


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kernel")
    ap.add_argument("offset", help="vtable byte offset (hex), e.g. 0x2b8")
    ap.add_argument("--kext", default="com.apple.iokit.IOSurface")
    ap.add_argument("--window", type=int, default=8)
    ap.add_argument("--max", type=int, default=40)
    args = ap.parse_args(argv)

    off = int(args.offset, 16)
    data = open(args.kernel, "rb").read()
    regions = kext_regions(data)

    names = ([n for _f, _v, n in find_fileset_entries(data)]
             if args.kext.upper() == "ALL" else [args.kext])
    print(f"kernel  : {args.kernel}")
    print(f"offset  : {off:#x}  (slot {off // 8})")
    print(f"kexts   : {len(names)}")

    total = 0
    for nm in names:
        try:
            _n, _base, starts = decode_funcstarts(data, nm)
        except SystemExit:
            continue
        sst = sorted(starts)
        _kname, sections, _rng = kext_sections(data, nm)
        taddr, text = get_section(data, sections, "__TEXT_EXEC", "__text")
        if not text:
            continue
        insns = list(disasm_all(MD, text, taddr))
        hits = []
        for i, ins in enumerate(insns):
            if ins.mnemonic != "ldr":
                continue
            o = ins.op_str
            if f"#0x{off:x}]" not in o:
                continue
            j = i + 1
            while j < min(i + 1 + args.window, len(insns)):
                w = insns[j].bytes
                if len(w) == 4:
                    v = int.from_bytes(w, "little")
                    if (v & IND_MASK) in INDIRECT:
                        hits.append((ins.address, insns[j].mnemonic,
                                     insns[j].address))
                        break
                j += 1
        for load_va, branch, br_va in hits[:args.max]:
            k = bisect.bisect_right(sst, load_va) - 1
            fn = sst[k] if k >= 0 else None
            total += 1
            print(f"  {nm}")
            print(f"      load   {load_va:#x}   indirect {branch} @ {br_va:#x}")
            print(f"      in fn  {fn and hex(fn)}")
    print(f"\ntotal indirect call sites through offset {off:#x}: {total}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
