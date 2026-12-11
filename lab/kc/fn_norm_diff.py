#!/usr/bin/env python3
"""Normalized instruction-level diff between two functions in kernelcaches.

Usage:
    fn_norm_diff.py <kc1> <va1> <kc2> <va2> [--max N]

Each function is decoded from <va> until the first `retab` or an unconditional
`b` whose target leaves the function window. Two views are printed:

  * skeleton  - every immediate (branch targets, displacements, adrp literals,
                constants) is masked.  Equal skeletons mean the two functions
                have the same instruction/register structure and differ only in
                encoded constants.
  * diff      - difflib over `mnemonic operands` with in-function branch
                targets rewritten to function-relative offsets, so a pure code
                insertion shows up as one INSERT block plus a uniform shift of
                the tail, not as dozens of false positives.

Addresses are VAs; the fileset segment map from dis_va is used for file
offsets.  Kext text in an iOS kernelcache is mapped by `build_segments`.
"""
import argparse
import difflib
import re
import sys

import capstone

sys.path.insert(0, "lab/kc")
from dis_va import build_segments, va2fo  # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def load(path, va, maxn=0x800):
    data = open(path, "rb").read()
    segl = build_segments(data)
    fo, _, _ = va2fo(segl, va)
    if fo is None:
        raise SystemExit(f"{va:#x} is not mapped in {path}")
    out = []
    for insn in MD.disasm(data[fo:fo + maxn], va):
        out.append(insn)
        if insn.mnemonic == "retab":
            break
        if insn.mnemonic == "b":
            try:
                target = int(insn.op_str.replace("#", ""), 16)
            except ValueError:
                target = None
            if target is not None and not (va <= target < va + maxn):
                break
    return out


def skeleton(insn):
    ops = re.sub(r"#?-?0x[0-9a-f]+", "#@", insn.op_str)
    ops = re.sub(r"#-?\d+", "#@", ops)
    return f"{insn.mnemonic} {ops}".strip()


def normalized(insn, start):
    mnem, ops = insn.mnemonic, insn.op_str
    if mnem in ("b", "bl", "cbz", "cbnz", "tbz", "tbnz") or mnem.startswith("b."):
        def repl(mo):
            target = int(mo.group(0), 16)
            delta = target - start
            return f"@+0x{delta:x}" if 0 <= delta < 0x1000 else mo.group(0)
        ops = re.sub(r"0x[0-9a-f]+", repl, ops)
    if mnem == "adrp":
        ops = re.sub(r"0x[0-9a-f]+",
                     lambda mo: f"@{int(mo.group(0), 16) - start:#x}", ops)
    return f"{mnem} {ops}".strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("kc1")
    ap.add_argument("va1", type=lambda x: int(x, 0))
    ap.add_argument("kc2")
    ap.add_argument("va2", type=lambda x: int(x, 0))
    ap.add_argument("--max", type=lambda x: int(x, 0), default=0x800)
    args = ap.parse_args()
    if kcimage is not None:
        kcimage.guard_pair(args.kc1, args.kc2)

    f1 = load(args.kc1, args.va1, args.max)
    f2 = load(args.kc2, args.va2, args.max)

    print(f"fn1 {args.va1:#x} insns={len(f1)} span=0x{f1[-1].address + 4 - args.va1:x}")
    print(f"fn2 {args.va2:#x} insns={len(f2)} span=0x{f2[-1].address + 4 - args.va2:x}")

    same = len(f1) == len(f2) and all(skeleton(a) == skeleton(b) for a, b in zip(f1, f2))
    print(f"skeleton equal: {same}")
    if not same and len(f1) == len(f2):
        for idx, (a, b) in enumerate(zip(f1, f2)):
            if skeleton(a) != skeleton(b):
                print(f"  first skeleton diff at {idx}: {skeleton(a)!r} != {skeleton(b)!r}")
                break

    a = [normalized(i, args.va1) for i in f1]
    b = [normalized(i, args.va2) for i in f2]
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    print(f"\nnormalized diff  similarity={sm.ratio():.4f}")
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            print(f"  = {i2 - i1:3d}  fn1+0x{f1[i1].address - args.va1:03x}"
                  f"..{f1[i2 - 1].address + 4 - args.va1:#05x}  "
                  f"fn2+0x{f2[j1].address - args.va2:03x}")
        else:
            print(f"  {tag.upper()}")
            for k in range(i1, i2):
                print(f"    - fn1+0x{f1[k].address - args.va1:03x}  {a[k]}")
            for k in range(j1, j2):
                print(f"    + fn2+0x{f2[k].address - args.va2:03x}  {b[k]}")


if __name__ == "__main__":
    main()
