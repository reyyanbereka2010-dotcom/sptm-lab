#!/usr/bin/env python3
"""Sweep every kext for functions that gained a guard between two kernelcaches.

`kext_bounds_diff.py` does this one kext at a time and reloads both 67 MB
kernelcaches per invocation. This driver loads each image once, skips every
function whose canonical instruction sequence is identical on both sides (the
overwhelming majority), and similarity-matches only the rest.

The output is a ranking, not a verdict: a function that gained a `cmp` +
`b.hi` is a *lead* that a bounds check was added there. Whether the pre-fix
code was exploitable has to be read out of the A-side disassembly.

Usage:
  kext_guard_sweep.py [--min-guards 1] [--json OUT] [--kext NAME ...]
  (expects ./kernel-24A446.decompressed and ./kernel-24B119.decompressed)
"""
import argparse
import difflib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import capstone                                                    # noqa: E402

import kext_bounds_diff as KD                                      # noqa: E402
import kext_func_diff as K                                         # noqa: E402

A_PATH = "kernel-24A446.decompressed"
B_PATH = "kernel-24B119.decompressed"

# Length tolerance when pairing a changed function with its fixed twin. A
# validation prologue can add dozens of instructions, so a fixed +-12 window
# misses exactly the fixes worth finding. Scale with function size, but CAP it:
# a proportional window is quadratic on the 20k-function core kernel (it spent
# 19 min at 100% CPU on com.apple.kernel before this cap existed), and a fix
# that adds more than ~64 instructions to one function is a rewrite, not a fix.
def window(n):
    w = min(max(24, n // 8), 64)
    return range(-w, w + 1)


def norm_kext(data, name):
    _n, sections, _regs = K.kext_sections(data, name)
    va, blob = K.get_section(data, sections, "__TEXT_EXEC", "__text")
    if not blob:
        va, blob = K.get_section(data, sections, "__TEXT", "__text")
    if not blob:
        return None, None
    out = []
    for off, body in K.split_functions(blob):
        ins = [KD._canon(i) for i in KD.disasm_all(KD._MD, body, va + off)]
        out.append((off, tuple(ins)))
    return va, out


def pair_and_score(fa, fb):
    """Return (n_changed, n_with_guard, guard_total, rows)."""
    by_exact = {}
    by_len = {}
    for off, ins in fb:
        by_exact.setdefault(ins, off)
        by_len.setdefault(len(ins), []).append((off, ins))

    changed = 0
    with_guard = 0
    guard_total = 0
    rows = []

    for offA, insA in fa:
        if len(insA) < 6:
            continue
        if insA in by_exact:
            continue
        changed += 1

        best = None
        for dl in window(len(insA)):
            for offB, insB in by_len.get(len(insA) + dl, ()):
                q = difflib.SequenceMatcher(a=insA, b=insB, autojunk=False).quick_ratio()
                if best is not None and q <= best[0]:
                    continue
                r = difflib.SequenceMatcher(a=insA, b=insB, autojunk=False).ratio()
                if best is None or r > best[0]:
                    best = (r, offB, insB)
        if best is None or best[0] < 0.6:
            continue
        r, offB, insB = best
        if r > 0.985 and len(insA) == len(insB):
            continue

        adds = KD.added_insns(list(insA), list(insB))
        g = KD.guard_count(adds)
        if g:
            with_guard += 1
            guard_total += g
            rows.append({"a_off": offA, "b_off": offB, "ratio": round(r, 3),
                         "guards": g, "n_a": len(insA), "n_b": len(insB),
                         "added": adds[:16]})
    return changed, with_guard, guard_total, rows


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-guards", type=int, default=1)
    ap.add_argument("--json", default="")
    ap.add_argument("--kext", action="append", default=[])
    args = ap.parse_args(argv)

    dA = KD.load(A_PATH)
    dB = KD.load(B_PATH)

    if args.kext:
        names = args.kext
    else:
        # Every kext the A image carries, taken from the same region table the
        # rest of the tooling uses (fileset entries, already deduplicated).
        regs = K._regions(dA)                                      # noqa: SLF001
        names = sorted({kn for _f0, _f1, _va, kn, _sn in regs
                        if kn and kn.startswith("com.apple.")})

    results = []
    for i, name in enumerate(names, 1):
        try:
            vaA, fa = norm_kext(dA, name)
            vaB, fb = norm_kext(dB, name)
        except Exception as e:                                    # noqa: BLE001
            print(f"[{i}/{len(names)}] {name}: skip ({type(e).__name__}: {e})", file=sys.stderr)
            continue
        if not fa or not fb:
            print(f"[{i}/{len(names)}] {name}: not present in both images", file=sys.stderr)
            continue
        changed, with_guard, guard_total, rows = pair_and_score(fa, fb)
        if with_guard:
            results.append({"kext": name, "changed": changed, "guard_fns": with_guard,
                            "guards": guard_total, "rows": rows})
            print(f"[{i}/{len(names)}] {name}: {with_guard} guard-fns / {guard_total} guards "
                  f"({changed} changed)", flush=True)

    results.sort(key=lambda r: (-r["guard_fns"], -r["guards"]))
    print("\n=== ranking (guard-fns desc) ===")
    for r in results:
        print(f"{r['guard_fns']:4d} fns  {r['guards']:4d} guards  {r['changed']:5d} changed  {r['kext']}")

    if args.json:
        with open(args.json, "w") as fh:
            json.dump(results, fh, indent=1)
        print(f"\nwrote {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
