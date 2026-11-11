#!/usr/bin/env python3
"""Resolve every adrp+add / adrp+ldr cstring reference inside a function.

Usage:
  fn_strings.py <kernel> <va> [--n 2000]
"""
_REPO = __import__("os").path.dirname(__import__("os").path.dirname(__import__("os").path.dirname(__import__("os").path.abspath(__file__))))
__import__('sys').path.append(__import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.abspath(__file__))))
from arm64_sweep import disasm_all  # noqa: E402
import argparse
import re
import sys

sys.path.insert(0, _REPO + "/lab/kc")
import capstone  # noqa: E402
import kcfileset as KF  # noqa: E402
import funcstarts  # noqa: E402
import isa_mnem  # noqa: E402

_VECTOR_LOADS = ("ld1", "ld2", "ld3", "ld4")

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
MD.detail = True       # regs_access() for clobber invalidation


def written_x(ins):
    """x-registers written by `ins` (a 32-bit `wN` write is normalised to `xN`)."""
    try:
        _, w = ins.regs_access()
    except Exception:
        return ()
    out = set()
    for r in w:
        n = ins.reg_name(r)
        if n[:1] == "w" and n[1:].isdigit():
            out.add("x" + n[1:])
        elif n[:1] == "x":
            out.add(n)
    return out


def _invalidate(vals, ins, keep=None):
    """Drop every tracked register `ins` writes, except the one just defined."""
    for r in written_x(ins):
        if r != keep:
            vals.pop(r, None)


def kext_of(data, va):
    for fo, vm, nm in KF.fileset_entries(data):
        K = KF.Kext(data, fo, vm, nm)
        for seg, sect, a, s, off in K.sections:
            if a <= va < a + s:
                return K
    return None


def read(data, K, va, n=200):
    for seg, sect, a, s, fo in K.sections:
        if a <= va < a + s:
            o = fo + (va - a)
            return data[o:o + n]
    return None


def cstr(data, K, va):
    b = read(data, K, va)
    if not b:
        return None
    i = b.find(b"\0")
    if i <= 0:
        return None
    try:
        t = b[:i].decode("utf-8")
    except Exception:
        return None
    return t if all(32 <= ord(c) < 127 for c in t) else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("kernel")
    ap.add_argument("va")
    ap.add_argument("--n", type=int, default=4000)
    args = ap.parse_args()
    data = open(args.kernel, "rb").read()
    va = int(args.va, 16)
    K = kext_of(data, va)
    _, _, starts = funcstarts.decode(data, K.name)
    starts = sorted(set(starts))
    import bisect
    i = bisect.bisect_right(starts, va) - 1
    st = starts[i]
    en = starts[i + 1] if i + 1 < len(starts) else va + args.n
    body = read(data, K, st, en - st)
    print(f"kext={K.name} fn={st:#x}..{en:#x}")
    # register VALUE map (not a page map): adrp installs a page, and
    # `add xD, xS, #imm` installs val[xS]+imm (including write-backs to xS), so
    # later `[reg, #off]` uses resolve correctly.  The old page map left xS at
    # the page after a write-back and mis-resolved every later use.  Any other
    # definition of a tracked register invalidates it (clobber invalidation) so
    # a reloaded register is not read through its stale page.
    vals = {}
    for ins in disasm_all(MD, body, st):
        op = ins.op_str
        m = ins.mnemonic
        if m == "adrp":
            mm = re.match(r"(x\d+), #(0x[0-9a-f]+)", op)
            if mm:
                vals[mm.group(1)] = int(mm.group(2), 16)
            else:
                vals.pop(op.split(",")[0].strip(), None)
            _invalidate(vals, ins, keep=op.split(",")[0].strip())
            continue
        if m == "add":
            mm = re.match(r"(x\d+), (x\d+), #(0x[0-9a-f]+)", op)
            if mm and mm.group(2) in vals:
                vals[mm.group(1)] = vals[mm.group(2)] + int(mm.group(3), 16)
                txt = cstr(data, K, vals[mm.group(1)])
                if txt:
                    print(f"  {ins.address:#x}  {txt}")
            elif mm:
                vals.pop(mm.group(1), None)
            if mm:
                _invalidate(vals, ins, keep=mm.group(1))
            else:
                _invalidate(vals, ins)
            continue
        if isa_mnem.is_load(m) and not m.startswith(_VECTOR_LOADS) and "[" in op:
            # load through a tracked address register; destination may differ
            # from the base (the old regex `reg, reg, #imm` never matched a
            # bracket operand, so the whole load path was dead).
            mm = re.match(r"(x\d+), \[(x\d+)(?:, #(0x[0-9a-f]+))?\]", op)
            if mm:
                if mm.group(2) in vals:
                    target = vals[mm.group(2)] + (
                        int(mm.group(3), 16) if mm.group(3) else 0)
                    txt = cstr(data, K, target)
                    if txt:
                        print(f"  {ins.address:#x}  {txt}")
                vals.pop(mm.group(1), None)   # the load clobbers the dest
            _invalidate(vals, ins)
            continue
        if m in ("mov", "movz", "adr"):
            d = op.split(",")[0].strip()
            if d in vals:
                vals.pop(d, None)
        _invalidate(vals, ins)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
