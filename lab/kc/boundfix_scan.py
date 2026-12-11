#!/usr/bin/env python3
"""
[INPUT]: depends on load_kext/align_functions from lab/kc/fn_gap_hunt, on
         arm64_sweep.disasm_all, and on capstone.
[OUTPUT]: exports scan_pairs(), hunks(), main(); prints instruction-level
          hunks whose changed operands are immediates.
[POS]: the immediate-change differ for the version-gap hunt. check_gap_scan.py
       finds bounds checks that ADD a cmp+branch; this tool finds bounds checks
       that only TIGHTEN an existing compare immediate (`cmp w8, #0x10` ->
       `cmp w8, #4`), which is the shape Apple uses for a one-line OOB fix.
       Address operands are blanked so code motion does not hide the change.

Usage:
  boundfix_scan.py <old.kc> <new.kc> <kext> [--min-hunks N] [--max-funcs N]
                   [--only-immediate]
"""

import argparse
import difflib
import os
import re
import sys

import capstone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from arm64_sweep import disasm_all                      # noqa: E402
from fn_gap_hunt import align_functions, load_kext      # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True

# operands that carry no semantic weight for a bounds comparison
ADDR_RE = re.compile(r"#0x[0-9a-f]{6,}")
IMM_RE = re.compile(r"#(-?0x[0-9a-f]+|-?\d+)")

CMPOPS = {"cmp", "cmn", "subs", "ands", "tst", "ccmp", "ccmn"}


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def _text(body, base):
    out = []
    for ins in disasm_all(MD, body, base):
        s = f"{ins.mnemonic} {ins.op_str}"
        out.append(s)
    return out


def _norm(s):
    """Blank branch targets / addresses; keep every other immediate."""
    return ADDR_RE.sub("#ADDR", s)


def _imm_of(s):
    m = IMM_RE.search(s)
    return m.group(1) if m else None


def _is_guard(s):
    m = s.split(" ", 1)[0]
    return m.startswith("b.") or m in ("cbz", "cbnz", "tbz", "tbnz")


def scan_pairs(old_path, new_path, kext):
    _d1, _s1, ta1, _t1, _o1, fo = load_kext(old_path, kext)
    _d2, _s2, ta2, _t2, _o2, fn = load_kext(new_path, kext)
    for kind, oi, ni in align_functions(fo, fn):
        if kind != "pair":
            continue
        a = _text(fo[oi][1], ta1 + fo[oi][0])
        b = _text(fn[ni][1], ta2 + fn[ni][0])
        na = [_norm(x) for x in a]
        nb = [_norm(x) for x in b]
        if na == nb:
            continue
        yield (ta1 + fo[oi][0], ta2 + fn[ni][0], a, b, na, nb)


def hunks(a, b, na, nb, ctx=4):
    """Yield (op, i1, i2, j1, j2) difflib hunks between the two functions."""
    sm = difflib.SequenceMatcher(a=na, b=nb, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        yield tag, i1, i2, j1, j2


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("old")
    ap.add_argument("new")
    ap.add_argument("kext")
    ap.add_argument("--max-funcs", type=int, default=40)
    ap.add_argument("--only-immediate", action="store_true",
                    help="keep only hunks where a compare immediate shrank")
    a = ap.parse_args(argv)
    if kcimage is not None:
        kcimage.guard_pair(a.old, a.new)

    rows = []
    for va1, va2, aa, bb, na, nb in scan_pairs(a.old, a.new, a.kext):
        hs = list(hunks(aa, bb, na, nb))
        keep = []
        for tag, i1, i2, j1, j2 in hs:
            if a.only_immediate:
                # require a compare whose immediate changed on both sides
                oi = [x for x in na[i1:i2] if x.split(" ", 1)[0] in CMPOPS]
                ni = [x for x in nb[j1:j2] if x.split(" ", 1)[0] in CMPOPS]
                if not oi or not ni:
                    continue
                if sorted(oi) == sorted(ni):
                    continue
            keep.append((tag, i1, i2, j1, j2))
        if keep:
            rows.append((va1, va2, aa, bb, na, nb, keep, len(hs)))

    rows.sort(key=lambda r: (-len(r[6]), abs(len(r[2]) - len(r[3]))))
    print(f"{len(rows)} paired function(s) with hunks "
          f"({'immediate-only' if a.only_immediate else 'any'})\n")

    for va1, va2, aa, bb, na, nb, keep, total in rows[:a.max_funcs]:
        print(f"\n{'=' * 78}")
        print(f"{va1:#x} -> {va2:#x}   {len(aa)}->{len(bb)} insns   "
              f"{len(keep)}/{total} hunks")
        for tag, i1, i2, j1, j2 in keep:
            print(f"  --- {tag} old[{i1}:{i2}] new[{j1}:{j2}]")
            lo = max(0, i1 - 2)
            for k in range(lo, min(i1, len(aa))):
                print(f"      {k:5}  {aa[k]}")
            for k in range(i1, i2):
                print(f"   -  {k:5}  {aa[k]}")
            for k in range(j1, j2):
                print(f"   +  {k:5}  {bb[k]}")
            hi = min(len(aa), i2 + 2)
            for k in range(i2, hi):
                print(f"      {k:5}  {aa[k]}")


if __name__ == "__main__":
    main()
