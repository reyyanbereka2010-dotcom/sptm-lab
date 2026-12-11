#!/usr/bin/env python3
"""
[INPUT]: depends on load_kext/align_functions from lab/kc/fn_gap_hunt and on
         capstone.
[OUTPUT]: exports scan(), main(); ranks changed function pairs by how many
          comparison+branch checks they gained.
[POS]: precision filter of the version-diff hunt. fn_gap_hunt prints every
       changed function, which is dominated by log-string edits. A bounds fix
       has a distinct shape -- it adds a `cmp` and a conditional branch before
       a memory access -- so ranking by that delta surfaces the security
       changes without reading hundreds of diffs.

Usage:
  check_gap_scan.py <old.kc> <new.kc> <kext> [--min-gain N] [--max-funcs N]
                    [--show N]
"""

import argparse
import os
import sys

import capstone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from arm64_sweep import disasm_all                      # noqa: E402
from fn_gap_hunt import align_functions, load_kext      # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True

CMP = {"cmp", "cmn", "subs", "ands", "tst"}
CONDBR = {"b.eq", "b.ne", "b.hs", "b.lo", "b.hi", "b.ls", "b.ge", "b.lt",
          "b.gt", "b.le", "b.mi", "b.pl", "b.vs", "b.vc", "b.cs", "b.cc",
          "cbz", "cbnz", "tbz", "tbnz"}


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def _counts(body, base):
    """(comparisons, conditional branches, instructions) for one function."""
    c = b = n = 0
    for ins in disasm_all(MD, body, base):
        n += 1
        m = ins.mnemonic
        if m in CMP:
            c += 1
        elif m in CONDBR:
            b += 1
    return c, b, n


def scan(old_path, new_path, kext):
    """Yield (old_va, new_va, d_insns, d_cmp, d_br, old_counts, new_counts)."""
    _d1, _s1, ta1, _t1, _o1, fo = load_kext(old_path, kext)
    _d2, _s2, ta2, _t2, _o2, fn = load_kext(new_path, kext)
    for kind, oi, ni in align_functions(fo, fn):
        if kind != "pair":
            continue
        co = _counts(fo[oi][1], ta1 + fo[oi][0])
        cn = _counts(fn[ni][1], ta2 + fn[ni][0])
        yield (ta1 + fo[oi][0], ta2 + fn[ni][0],
               cn[2] - co[2], cn[0] - co[0], cn[1] - co[1], co, cn)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("old")
    ap.add_argument("new")
    ap.add_argument("kext")
    ap.add_argument("--min-gain", type=int, default=1)
    ap.add_argument("--max-funcs", type=int, default=25)
    ap.add_argument("--show", type=int, default=0,
                    help="also print the diff for the first N results")
    a = ap.parse_args(argv)
    if kcimage is not None:
        kcimage.guard_pair(a.old, a.new)

    rows = [r for r in scan(a.old, a.new, a.kext)
            if r[3] >= a.min_gain and r[4] >= a.min_gain]
    rows.sort(key=lambda r: (-(r[3] + r[4]), abs(r[2])))
    print(f"{len(rows)} function(s) gained >= {a.min_gain} cmp and "
          f">= {a.min_gain} conditional branch\n")
    print(f"{'old VA':>18} {'new VA':>18} {'dins':>5} {'dcmp':>5} {'dbr':>4}  "
          f"old(cmp,br,ins) -> new(cmp,br,ins)")
    for va1, va2, di, dc, db, co, cn in rows[:a.max_funcs]:
        print(f"{va1:#018x} {va2:#018x} {di:>5} {dc:>5} {db:>4}  "
              f"{co} -> {cn}")

    if a.show:
        from fn_gap_hunt import _insn_text, _first_divergence, _insn_norm
        _d1, _s1, ta1, _t1, _o1, fo = load_kext(a.old, a.kext)
        _d2, _s2, ta2, _t2, _o2, fn = load_kext(a.new, a.kext)
        for va1, va2, *_rest in rows[:a.show]:
            oi = next(i for i, f in enumerate(fo) if ta1 + f[0] == va1)
            ni = next(i for i, f in enumerate(fn) if ta2 + f[0] == va2)
            ia = _insn_text(fo[oi][1], va1)
            ib = _insn_text(fn[ni][1], va2)
            k = _first_divergence(_insn_norm(fo[oi][1], va1),
                                  _insn_norm(fn[ni][1], va2))
            print(f"\n--- {va1:#x} -> {va2:#x}  {len(ia)}->{len(ib)}  "
                  f"first diff {k}")
            for j in range(max(0, k - 10), min(max(len(ia), len(ib)), k + 22)):
                x = ia[j] if j < len(ia) else ""
                y = ib[j] if j < len(ib) else ""
                print(f"  {' ' if x == y else '!'} {j:5}  {x:<40} | {y}")


if __name__ == "__main__":
    main()
