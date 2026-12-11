#!/usr/bin/env python3
"""Dump one function from a kernelcache, annotated.

Built for primitive hunting: given a VA, show the whole function with
  * string references resolved (adrp+add and adrp+ldr folded to the cstring), and
  * every constant kept visible,
so the question "does the data this code reads ever leave the kernel?" can be
answered by reading it.

The kext containing the VA is located automatically, so callers/callees and
section names stay meaningful.

Usage:
  func_dump.py <kernel.decompressed> <va> [--len N] [--no-strings]
"""
import argparse
import bisect
import os
import sys

import capstone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kext_callers import kext_regions                    # noqa: E402
from kext_func_diff import get_section, kext_sections    # noqa: E402
from funcstarts import decode as decode_funcstarts       # noqa: E402
from arm64_sweep import disasm_all                       # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def kext_containing(regions, va):
    for f0, f1, v, kn, sn in regions:
        if v <= va < v + (f1 - f0):
            return kn, sn
    return None, None


def cstring_at(sections, data, va):
    for seg, sn, addr, sz, fo in sections:
        if sz and addr <= va < addr + sz and "cstring" in sn:
            end = data.find(b"\x00", fo + (va - addr))
            if end > 0:
                s = data[fo + (va - addr):end]
                if all(32 <= b < 127 for b in s):
                    return s.decode()
                return None
    return None


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kernel")
    ap.add_argument("va")
    ap.add_argument("--len", type=int, default=0)
    ap.add_argument("--no-strings", action="store_true")
    args = ap.parse_args(argv)
    if kcimage is not None:
        kcimage.guard(args.kernel)

    va = int(args.va, 16)
    data = open(args.kernel, "rb").read()
    regions = kext_regions(data)
    kn, sn = kext_containing(regions, va)
    if kn is None:
        return print(f"{va:#x} is not inside any mapped section") or 1
    print(f"kext     : {kn}")
    print(f"section  : {sn}")

    _n, sections, _r = kext_sections(data, kn)
    taddr, text = get_section(data, sections, "__TEXT_EXEC", "__text")
    if not text:
        taddr, text = get_section(data, sections, "__TEXT", "__text")

    # function extent from LC_FUNCTION_STARTS
    lo, hi = va, va + (args.len or 0x800)
    if not args.len:
        try:
            _kn, _b, starts = decode_funcstarts(data, kn)
            sst = sorted(starts)
            i = bisect.bisect_right(sst, va) - 1
            if i >= 0 and sst[i] == va and i + 1 < len(sst):
                hi = sst[i + 1]
        except SystemExit:
            pass
    n = min(hi - va, 4000) // 4
    print(f"function : {va:#x} .. {lo + n * 4:#x}  ({n} instructions)\n")

    page = {}
    for ins in disasm_all(MD, text[va - taddr: va - taddr + n * 4], va):
        m, ops = ins.mnemonic, ins.op_str
        note = ""
        if m == "adrp":
            try:
                page[ins.reg_name(ins.operands[0].reg)] = ins.operands[1].imm
            except Exception:
                pass
            print(f"  {ins.address:#x}  {m:8s} {ops}")
            continue
        if not args.no_strings:
            src = None
            for o in ins.operands:
                if o.type == capstone.arm64.ARM64_OP_REG:
                    if src is None:
                        src = ins.reg_name(o.reg)
                elif o.type == capstone.arm64.ARM64_OP_IMM and src in page:
                    target = page.pop(src) + o.imm
                    s = cstring_at(sections, data, target)
                    note = f'   ; "{s}"' if s else f"   ; {target:#x}"
                elif o.type == capstone.arm64.ARM64_OP_MEM:
                    b = ins.reg_name(o.mem.base)
                    if b in page:
                        target = page.pop(b) + o.mem.disp
                        s = cstring_at(sections, data, target)
                        note = f'   ; "{s}"' if s else f"   ; {target:#x}"
        print(f"  {ins.address:#x}  {m:8s} {ops}{note}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
