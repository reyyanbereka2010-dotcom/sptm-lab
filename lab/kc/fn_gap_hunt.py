#!/usr/bin/env python3
"""
[INPUT]: depends on kext_sections/get_section from lab/kc/kext_func_diff, on
         _exact_starts/_split from lab/kc/patch_hunt_exact, on shape from
         lab/kc/semdiff (address-blind normalisation), and on disasm_all from
         lab/kc/arm64_sweep.
[OUTPUT]: exports align_functions(), main(); prints per-function diffs for the
          functions that changed between two builds of one kext.
[POS]: the reading tool of the version-diff hunt. patch_hunt_semantic ranks
       kexts; this resolves one kext into the exact functions that changed and
       prints the instruction delta at the divergence point, so an added bounds
       check is visible instead of inferred.

Why this exists. semdiff.py indexes functions by the `bti c` scan, and
fn_norm_diff.py decodes until `retab`, so neither agrees with
LC_FUNCTION_STARTS boundaries. On IOHIDFamily 23E254 -> 23F77, semdiff
reported "changed function #73, 102/105 instructions" for an address that is a
4-instruction OSMetaClass thunk. Function identity has to come from the
loader's own table.

Method. Both kernels are split at LC_FUNCTION_STARTS. Each function body is
hashed with semdiff.shape, which blanks address-derived operands and keeps data
constants. The two hash sequences are aligned with difflib.SequenceMatcher:
equal runs are unchanged functions, replace runs are paired in order. A pair
with different hashes is a real change and gets an instruction diff.

Usage:
  fn_gap_hunt.py <old.kc> <new.kc> <kext> [--max-funcs N] [--context N]
                 [--min-insns N] [--only GROW|SHRINK|ANY]
"""

import argparse
import difflib
import os
import sys

import capstone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from arm64_sweep import disasm_all                        # noqa: E402
from kext_func_diff import get_section, kext_sections      # noqa: E402
from patch_hunt_exact import _exact_starts, _split         # noqa: E402
from semdiff import shape                                  # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def load_kext(path, name):
    """Return (data, sections, taddr, text, offs, [(off, body, hash)])."""
    data = open(path, "rb").read()
    _n, sections, _rng = kext_sections(data, name)
    taddr, text = get_section(data, sections, "__TEXT_EXEC", "__text")
    if not text:
        taddr, text = get_section(data, sections, "__TEXT", "__text")
    if not text:
        raise SystemExit(f"{name}: no __text in {path}")
    offs = _exact_starts(data, name, taddr, text)
    if not offs:
        raise SystemExit(f"{name}: no LC_FUNCTION_STARTS in {path}")
    funcs = []
    for off, body in _split(text, offs):
        h, _insns = shape(body, taddr + off)
        funcs.append((off, body, h))
    return data, sections, taddr, text, offs, funcs


def align_functions(old, new):
    """Yield (kind, old_idx, new_idx) over aligned function sequences.

    kind is 'same', 'pair' (both present, hash differs), 'old' (only in old)
    or 'new' (only in new).
    """
    sm = difflib.SequenceMatcher(None, [f[2] for f in old],
                                 [f[2] for f in new], autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                yield "same", i1 + k, j1 + k
        elif tag == "replace":
            for k in range(max(i2 - i1, j2 - j1)):
                oi = i1 + k if i1 + k < i2 else None
                ni = j1 + k if j1 + k < j2 else None
                if oi is not None and ni is not None:
                    yield "pair", oi, ni
                elif oi is not None:
                    yield "old", oi, None
                else:
                    yield "new", None, ni
        elif tag == "delete":
            for k in range(i1, i2):
                yield "old", k, None
        else:
            for k in range(j1, j2):
                yield "new", None, k


def _insn_text(body, base):
    return [f"{i.mnemonic} {i.op_str}".strip()
            for i in disasm_all(MD, body, base)]


def _insn_norm(body, base):
    """Address-blind per-instruction strings, aligned 1:1 with _insn_text."""
    _h, norm = shape(body, base)
    return norm


def _first_divergence(a, b):
    for k in range(min(len(a), len(b))):
        if a[k] != b[k]:
            return k
    return min(len(a), len(b))


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("old")
    ap.add_argument("new")
    ap.add_argument("kext")
    ap.add_argument("--max-funcs", type=int, default=40)
    ap.add_argument("--context", type=int, default=12)
    ap.add_argument("--min-insns", type=int, default=0)
    ap.add_argument("--only", choices=("GROW", "SHRINK", "ANY"), default="ANY")
    a = ap.parse_args(argv)
    if kcimage is not None:
        kcimage.guard_pair(a.old, a.new)

    _d1, _s1, ta1, _t1, _o1, fo = load_kext(a.old, a.kext)
    _d2, _s2, ta2, _t2, _o2, fn = load_kext(a.new, a.kext)

    print(f"kext      : {a.kext}")
    print(f"functions : old {len(fo)}  new {len(fn)}")

    changed = []
    only_old = []
    only_new = []
    for kind, oi, ni in align_functions(fo, fn):
        if kind == "old":
            only_old.append(oi)
            continue
        if kind == "new":
            only_new.append(ni)
            continue
        if kind == "same":
            continue
        ia = _insn_text(fo[oi][1], ta1 + fo[oi][0])
        ib = _insn_text(fn[ni][1], ta2 + fn[ni][0])
        na = _insn_norm(fo[oi][1], ta1 + fo[oi][0])
        nb = _insn_norm(fn[ni][1], ta2 + fn[ni][0])
        if len(ia) < a.min_insns and len(ib) < a.min_insns:
            continue
        delta = len(ib) - len(ia)
        if a.only == "GROW" and delta <= 0:
            continue
        if a.only == "SHRINK" and delta >= 0:
            continue
        changed.append((oi, ni, ia, ib, na, nb, delta))
    print(f"changed   : {len(changed)} paired  |  {len(only_old)} only-old  "
          f"|  {len(only_new)} only-new")

    changed.sort(key=lambda r: abs(r[6]))
    for oi, ni, ia, ib, na, nb, delta in changed[:a.max_funcs]:
        k = _first_divergence(na, nb)
        print(f"\n--- old {ta1 + fo[oi][0]:#x}  new {ta2 + fn[ni][0]:#x}  "
              f"{len(ia)}->{len(ib)} insns ({delta:+d})  first diff at {k}")
        lo = max(0, k - a.context)
        hi = min(max(len(ia), len(ib)), k + a.context)
        for j in range(lo, hi):
            x = ia[j] if j < len(ia) else ""
            y = ib[j] if j < len(ib) else ""
            mark = " " if j < len(na) and j < len(nb) and na[j] == nb[j] else "!"
            print(f"  {mark} {j:5}  {x:<44} | {y}")

    if only_old:
        print(f"\n=== functions only in OLD ({len(only_old)}) ===")
        for oi in only_old[:a.max_funcs]:
            print(f"  {ta1 + fo[oi][0]:#x}  {len(_insn_text(fo[oi][1], ta1 + fo[oi][0]))} insns")
    if only_new:
        print(f"\n=== functions only in NEW ({len(only_new)}) ===")
        for ni in only_new[:a.max_funcs]:
            print(f"  {ta2 + fn[ni][0]:#x}  {len(_insn_text(fn[ni][1], ta2 + fn[ni][0]))} insns")


if __name__ == "__main__":
    main()
