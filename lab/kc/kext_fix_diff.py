#!/usr/bin/env python3
"""Precise kext vuln<->fixed diff by prologue signature.

Pairs functions between kernel-24A446.decompressed (vuln) and
kernel-24B119.decompressed (fixed) using a prefix signature of the first N
normalized instructions (stable across the ~+0x40000 VA shifts), then reports
matched pairs whose *fixed* side gained a bounds guard
(cmp + b.hi/lo/hs/ls, brk #0xbffc, cbz/cbnz).

Usage: kext_fix_diff.py <kext> [--top N] [--min-guards N]
"""
__import__('sys').path.append(__import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.abspath(__file__))))
from arm64_sweep import disasm_all  # noqa: E402
import argparse
import os
import re
import sys
import difflib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import capstone  # noqa: E402
import kext_func_diff as K  # noqa: E402

A_PATH = "kernel-24A446.decompressed"
B_PATH = "kernel-24B119.decompressed"
MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
BIGHEX = re.compile(r"0x[0-9a-fA-F]{6,}")
GUARD = re.compile(r"^(b\.(hi|lo|hs|ls|cc|cs)|brk|cbz|cbnz|tbz|tbnz)\b")


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def canon(ins):
    return f"{ins.mnemonic} {BIGHEX.sub('0xA', ins.op_str)}".strip()


def funcs(data, name):
    _n, sections, _r = K.kext_sections(data, name)
    va, blob = K.get_section(data, sections, "__TEXT_EXEC", "__text")
    if not blob:
        va, blob = K.get_section(data, sections, "__TEXT", "__text")
    out = []
    for off, body in K.split_functions(blob):
        raw = list(disasm_all(MD, body, va + off))
        norm = [canon(i) for i in raw]
        out.append({"off": off, "va": va + off, "norm": norm, "raw": raw})
    return out, va, blob


def prefix(norm, k=14):
    body = [s for s in norm if not s.startswith("bti ")]
    return tuple(body[:k])


def guards(norm):
    return [s for s in norm if GUARD.match(s)]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("kext")
    ap.add_argument("--top", type=int, default=40)
    ap.add_argument("--min-guards", type=int, default=1)
    ap.add_argument("--pk", type=int, default=14)
    args = ap.parse_args(argv)
    if kcimage is not None:
        kcimage.guard_pair(A_PATH, B_PATH)

    dA = open(A_PATH, "rb").read()
    dB = open(B_PATH, "rb").read()
    fa, vaA, blobA = funcs(dA, args.kext)
    fb, vaB, blobB = funcs(dB, args.kext)
    print(f"{args.kext}: A {len(fa)} fns / B {len(fb)} fns")

    # A index: prefix -> list of funcs (and a shorter fallback prefix)
    idx = {}
    for f in fa:
        if len(f["norm"]) < 6:
            continue
        idx.setdefault(prefix(f["norm"], args.pk), []).append(f)

    paired = []
    for g in fb:
        if len(g["norm"]) < 6:
            continue
        cand = None
        for k in (args.pk, 10, 8, 6):
            cand = idx.get(prefix(g["norm"], k))
            if cand:
                break
        if not cand:
            continue
        # pick closest by ratio
        best = max(cand, key=lambda a: difflib.SequenceMatcher(
            a=a["norm"], b=g["norm"], autojunk=False).ratio())
        r = difflib.SequenceMatcher(a=best["norm"], b=g["norm"], autojunk=False).ratio()
        paired.append((r, best, g))

    rows = []
    for r, a, b in paired:
        ga = len(guards(a["norm"]))
        gb = len(guards(b["norm"]))
        gained = gb - ga
        if gained >= args.min_guards and (r < 0.999 or len(a["norm"]) != len(b["norm"])):
            adds = []
            sm = difflib.SequenceMatcher(a=a["norm"], b=b["norm"], autojunk=False)
            for tag, i1, i2, j1, j2 in sm.get_opcodes():
                if tag in ("insert", "replace"):
                    adds += b["norm"][j1:j2]
            added_guards = [s for s in adds if GUARD.match(s)]
            if added_guards:
                rows.append((len(added_guards), gained, r, a, b, added_guards, adds))

    rows.sort(key=lambda t: (-t[0], -t[1], t[2]))
    print(f"pairs with newly-added guards: {len(rows)}\n")
    for nag, gained, r, a, b, ag, adds in rows[: args.top]:
        print(f'A+{a["off"]:#07x} (VA {a["va"]:#x}, n{len(a["norm"])}) -> '
              f'B+{b["off"]:#07x} (VA {b["va"]:#x}, n{len(b["norm"])})  '
              f'ratio={r:.3f}  +guards={nag}  Δlen={len(b["norm"])-len(a["norm"])}')
        shown = [s for s in ag][:10]
        for s in shown:
            print(f"      + {s}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
