#!/usr/bin/env python3
"""Find IOKit dispatch tables of ANY stride in a kext, not just 0x20/0x28.

`method_table.py` decodes only two layouts (IOExternalMethodDispatch 24B,
IOExternalMethodDispatch2022 40B). Apple also ships dispatch tables with other
strides, so this tool enumerates candidate tables at arbitrary strides.

IMPORTANT on the reference filter: a real table can have NO on-disk pointer.
Cross-kext pointers are chained-import bind entries that are zero in the file,
so `build_refset` returns nothing for a live table (see the note in
`method_table.build_refset`). Requiring a reference therefore produces false
NEGATIVES, not just fewer false positives. `--require-ref` is opt-in and off by
default; candidates are always annotated with whether something points at them.

Usage:
  dispatch_any_stride.py <kernel.decompressed> <kext> [--strides 0x18,0x20,...]
"""
import argparse
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kext_callers import kext_regions                      # noqa: E402
from kext_func_diff import get_section, kext_sections      # noqa: E402
from kext_names import KextNameError, resolve_kext_name    # noqa: E402
from method_table import DEFAULT_BASE, build_refset, u32, u64  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kernel")
    ap.add_argument("kext")
    ap.add_argument("--strides", default="0x18,0x20,0x28,0x30,0x38,0x40,0x48,0x50,0x60")
    ap.add_argument("--min-entries", type=int, default=3)
    ap.add_argument("--require-ref", action="store_true",
                    help="only report tables with an in-image pointer. Unsound on "
                         "this kernel: live tables can be unreferenced on disk.")
    args = ap.parse_args(argv)

    strides = [int(x, 0) for x in args.strides.split(",")]
    data = open(args.kernel, "rb").read()
    regions = kext_regions(data)
    known = {kn for _f0, _f1, _va, kn, _sn in regions}
    try:
        kext = resolve_kext_name(args.kext, known)
    except KextNameError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    _res, sections, _r = kext_sections(data, kext)
    taddr, text = get_section(data, sections, "__TEXT_EXEC", "__text")
    if not text:
        taddr, text = get_section(data, sections, "__TEXT", "__text")
    tlo, thi = taddr, taddr + len(text)

    refset = build_refset(data, regions, sections, tlo, thi, kext)
    print(f"kext   : {kext}  __text {tlo:#x}..{thi:#x}")
    print(f"refset : {len(refset)} referenced VAs")

    def dec(fo):
        return DEFAULT_BASE + (u64(data, fo) & 0xFFFFFFFF)

    total = 0
    for stride in strides:
        for f0, f1, va, kn, sn in regions:
            if kn != kext or sn.endswith("__text") or f1 - f0 < stride * args.min_entries:
                continue
            off = f0
            while off + stride * args.min_entries <= f1:
                run = 0
                while off + stride * (run + 1) <= f1:
                    fn = dec(off + stride * run)
                    if not (tlo <= fn < thi):
                        break
                    run += 1
                tva = va + (off - f0)
                if run >= args.min_entries and (not args.require_ref or tva in refset):
                    total += 1
                    tag = "referenced" if tva in refset else "no in-image ref"
                    print(f"\nstride {stride:#x}  table @ {tva:#x}  in {sn}  entries={run}  [{tag}]")
                    for k in range(run):
                        e = off + stride * k
                        fn = dec(e)
                        fs = " ".join(f"{u32(data, e + 8 + 4 * j):#x}" for j in range((stride - 8) // 4))
                        print(f"  sel {k:3d}  fn {fn:#x}   u32[{fs}]")
                    off += stride * run
                else:
                    off += 8
    print(f"\nreferenced tables: {total}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
