#!/usr/bin/env python3
"""Show where a function diverges between 24A446 and a newer kernelcache.

Given an A-side VA and the matching B-side VA (from a kext_delta_scan JSON),
disassemble both, normalise absolute branch targets to function-relative
offsets, and print only the differing hunks with a few instructions of
surrounding context. Meant for reading a post-window "added bound guard"
candidate at the instruction level.

Usage:
  func_divergence.py <a_va> <b_va> <a_kext_index_json> [--ctx 6] [--max 400]
                     [--a-kc ...] [--b-kc ...]
or simply:
  func_divergence.py <a_va> <b_va> [--ctx 6]
"""
import argparse
import difflib
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN   # noqa: E402
from dis_va import build_segments, va2fo                          # noqa: E402

A_KC = os.environ.get("A_KC", "lab/kc/kernel-24A446.decompressed")
B_KC = os.environ.get("B_KC",
                      "/path/to/sptm-resources/lab/kc/kernel-24C5037i.decompressed")
MD = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def dis(path, va, n):
    data = open(path, "rb").read()
    segl = build_segments(data)
    fo, kn, sn = va2fo(segl, va)
    if fo is None:
        return [], "?"
    return [(i.address, i.mnemonic, i.op_str)
            for i in MD.disasm(data[fo:fo + n * 4], va)], kn


def norm(x, base):
    _a, m, o = x
    o = re.sub(r"0xfffffff[0-9a-f]+",
               lambda mm: "@+" + hex(int(mm.group(0), 16) - base), o)
    o = re.sub(r"0x[0-9a-f]+",
               lambda mm: "#" + hex(int(mm.group(0), 16)) if o.startswith("br") else mm.group(0), o)
    return f"{m} {o}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("a_va")
    ap.add_argument("b_va")
    ap.add_argument("--ctx", type=int, default=6)
    ap.add_argument("--max", type=int, default=600)
    ap.add_argument("--a-kc", default=A_KC)
    ap.add_argument("--b-kc", default=B_KC)
    args = ap.parse_args()
    if kcimage is not None:
        kcimage.guard_pair(args.a_kc, args.b_kc)
    A0 = int(args.a_va, 0)
    B0 = int(args.b_va, 0)
    A, ka = dis(args.a_kc, A0, args.max)
    B, kb = dis(args.b_kc, B0, args.max)
    sa = [norm(x, A0) for x in A]
    sb = [norm(x, B0) for x in B]
    print(f"A {args.a_kc} {A0:#x} ({ka}) n={len(A)}")
    print(f"B {args.b_kc} {B0:#x} ({kb}) n={len(B)}")
    sm = difflib.SequenceMatcher(None, sa, sb, autojunk=False)
    for op, a1, a2, b1, b2 in sm.get_opcodes():
        if op == "equal":
            continue
        print(f"\n### {op}  A[{a1}:{a2}] B[{b1}:{b2}]")
        lo = max(0, a1 - args.ctx)
        for k in range(lo, min(a2 + args.ctx, len(A))):
            tag = "  " if a1 <= k < a2 else "  "
            print(f"  A+{A[k][0]-A0:#06x}: {sa[k]}")
        for k in range(max(0, b1 - args.ctx), min(b2 + args.ctx, len(B))):
            print(f"  B+{B[k][0]-B0:#06x}: {sb[k]}")


if __name__ == "__main__":
    main()
