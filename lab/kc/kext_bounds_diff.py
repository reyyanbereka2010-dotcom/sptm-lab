#!/usr/bin/env python3
"""Kext-granular vulnerable<->fixed bounds-check diff.

For a kext present in both a vulnerable kernelcache and the fixed one, split
__text at `bti c` prologues, pair functions by address-blind similarity, and
report the changed pairs whose *fixed* side gained a bounds guard
(cmp + b.hi/b.lo/b.hs/b.ls or brk #0xbffc / cbz / cbnz).

Usage:
  kext_bounds_diff.py <kext> [--min-guards N] [--top N] [--show K]
  (expects ./kernel-24A446.decompressed and ./kernel-24B119.decompressed)
"""
__import__('sys').path.append(__import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.abspath(__file__))))
from arm64_sweep import disasm_all  # noqa: E402
import argparse
import difflib
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import capstone  # noqa: E402
import kext_func_diff as K  # noqa: E402

A_PATH = "kernel-24A446.decompressed"
B_PATH = "kernel-24B119.decompressed"
# tbz/tbnz are test-bit-and-branch guards; including cbz/cbnz but not them
# silently dropped bit-test-only fixes (see STATUS 291 / kext_delta_scan).
GUARD = re.compile(r"\b(b\.(hi|lo|hs|ls|cc|cs)|brk|cbz|cbnz|tbz|tbnz)\b")


def load(path):
    return open(path, "rb").read()


def kext_text(data, name):
    _n, sections, _regs = K.kext_sections(data, name)
    va, blob = K.get_section(data, sections, "__TEXT_EXEC", "__text")
    if not blob:
        va, blob = K.get_section(data, sections, "__TEXT", "__text")
    return va, blob, sections


_MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
_BIGHEX = re.compile(r"0x[0-9a-fA-F]{6,}")
_SMALLHEX = re.compile(r"#-?0x[0-9a-fA-F]+")


def _canon(ins):
    # fold kernel VAs / large constants; keep tiny offsets so guards stay visible
    s = _BIGHEX.sub("0xA", ins.op_str)
    return f"{ins.mnemonic} {s}".strip()


def norm(blob, va, sections):
    out = []
    for off, body in K.split_functions(blob):
        ins = [_canon(i) for i in disasm_all(_MD, body, va + off)]
        out.append((off, body, ins))
    return out


def guard_count(ins):
    return sum(1 for s in ins if GUARD.search(s))


def added_insns(a, b):
    """Instructions present in b but not covered by a (difflib insert ops)."""
    sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    adds = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag in ("insert", "replace"):
            adds.extend(b[j1:j2])
    return adds


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("kext")
    ap.add_argument("--min-guards", type=int, default=1)
    ap.add_argument("--top", type=int, default=25)
    ap.add_argument("--show", type=int, default=3,
                    help="dump this many changed functions' added insns")
    args = ap.parse_args(argv)

    dA = load(A_PATH)
    dB = load(B_PATH)
    vaA, blobA, secA = kext_text(dA, args.kext)
    vaB, blobB, secB = kext_text(dB, args.kext)
    fa = norm(blobA, vaA, secA)
    fb = norm(blobB, vaB, secB)
    print(f"{args.kext}: A {len(fa)} fns ({len(blobA):#x} B)  B {len(fb)} fns ({len(blobB):#x} B)")

    # index B by length for speed
    fb_by_len = {}
    for e in fb:
        fb_by_len.setdefault(len(e[2]), []).append(e)

    rows = []
    for offA, bodyA, insA in fa:
        if len(insA) < 6:
            continue
        cands = []
        # Scale the length tolerance with function size: a validation prologue
        # can add dozens of instructions, and a fixed +-12 window misses exactly
        # those fixes (verified on apfs +0xb4660, twin grew 15 insns). Capped,
        # because a proportional window is quadratic on the core kernel.
        _w = min(max(24, len(insA) // 8), 64)
        for dl in range(-_w, _w + 1):
            cands.extend(fb_by_len.get(len(insA) + dl, []))
        best = None
        for offB, bodyB, insB in cands:
            r = difflib.SequenceMatcher(a=insA, b=insB, autojunk=False).ratio()
            if best is None or r > best[0]:
                best = (r, offB, insB)
        if best is None or best[0] < 0.55:
            # fall back: global scan for short functions
            for offB, bodyB, insB in fb:
                r = difflib.SequenceMatcher(a=insA, b=insB, autojunk=False).quick_ratio()
                if best is not None and r < best[0]:
                    continue
                r2 = difflib.SequenceMatcher(a=insA, b=insB, autojunk=False).ratio()
                if best is None or r2 > best[0]:
                    best = (r2, offB, insB)
        if best is None:
            continue
        r, offB, insB = best
        if r > 0.985 and len(insA) == len(insB):
            continue
        adds = added_insns(insA, insB)
        g = guard_count(adds)
        if g >= args.min_guards:
            rows.append((g, r, offA, offB, len(insA), len(insB), adds, insA, insB))

    rows.sort(key=lambda t: (-t[0], t[1]))
    print(f"changed-with-guard functions: {len(rows)}  (min-guards={args.min_guards})\n")
    for g, r, offA, offB, na, nb, adds, insA, insB in rows[: args.top]:
        print(f"A+{offA:#07x} (n{na}) -> B+{offB:#07x} (n{nb})  ratio={r:.3f}  +{g} guards")
        for s in adds[:12]:
            print(f"      + {s}")
    if args.show and rows:
        print("\n==== detailed dump of first changed function ====")
        g, r, offA, offB, na, nb, adds, insA, insB = rows[0]
        print(f"A+{offA:#x} (VA {vaA+offA:#x}) -> B+{offB:#x} (VA {vaB+offB:#x})")
        print("-- A insns --")
        for s in insA:
            print("   ", s)
        print("-- B insns --")
        for s in insB:
            print("   ", s)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
