#!/usr/bin/env python3
"""Rank delta candidates by newly-gained bounds-check triples, with register
names blinded so linker/register-allocation churn does not hide structural
changes. A "check triple" is a maximal run containing an added bound load
(any plain memory load of `[R, ...]`) plus an added compare
(`cmp`/`subs`/`cmn`) plus an added conditional branch -- the ANE-fix shape.

Optionally also reports whether a register-indexed access follows the check.

Usage:
  blinded_scan.py [--json F ...] [--min-ratio 0.6] [--kext SUBSTR] [--limit 80]
"""
__import__('sys').path.append(__import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.abspath(__file__))))
from arm64_sweep import disasm_all  # noqa: E402
import argparse
import difflib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import capstone  # noqa: E402
import isa_mnem  # noqa: E402
import kcfileset as KF  # noqa: E402
import funcstarts  # noqa: E402

A_PATH = "lab/kc/kernel-24A446.decompressed"
B_PATH = "lab/kc/kernel-24B119.decompressed"
BIGHEX = re.compile(r"0x[0-9a-fA-F]{4,}")
BR = re.compile(r"^b\.(hi|lo|hs|ls|cs|cc|gt|ge|lt|le|eq|ne)\b|^cbnz|^cbz|^tbz|^tbnz")
# A bound can be 16/32/64-bit, so any load width counts, and the comparison can
# be `cmp`, `subs`, `cmn` or their conditional chained forms `ccmp`/`ccmn`
# (`cmp a,b; ccmp a,c,#2,hi; b.hi` is a two-sided bounds check).  The logical
# flag-setters (`tst`/`ands`/`bics`) are deliberately *not* compares: they test
# bits, which is the flag-gate shape `triage_bitguards` separates from bounds
# checks, so admitting them would conflate the two classes.  Bound-load
# membership must accept *every* plain load form.  Successive hand lists (`ldr`;
# then a slightly longer alternation) each omitted real families -- `ldp` (pair),
# `ldrsb` (signed byte), the unscaled `ldurb`/`ldurh`, and the acquire loads
# (`ldarb`/`ldapr`/`ldapur`) -- so ANE-shaped checks whose bound came from those
# forms produced no triple.  Membership is therefore derived from `isa_mnem`,
# minus the atomic read-modify-write family: `ldadd`/`cas`/`swp` both read and
# write and do not load a static bound, so they are not bound loads.
CMP = re.compile(r"^(cmp|subs|cmn|ccmp|ccmn)\b")
MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
# A register-indexed store in a *blinded* stream: every `x`/`w` register is
# folded to `R`, so an indexed address has a bare `R` as its second operand
# (`[R, R]`, `[R, R, lsl #3]`), while an immediate offset keeps its `#imm`.
# Store membership comes from `isa_mnem`; the original inline regex listed only
# `str|stp|stur`, so a register-indexed `strb`/`strh` reported
# `idx_store_added=False`.
IDX_OPERAND = re.compile(r"\[\s*[^,\]]+,\s*R\b")


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def _is_indexed_store(s):
    n = s.split(" ", 1)[0]
    return (bool(IDX_OPERAND.search(s))
            and isa_mnem.is_store(n, s[len(n):].strip() or None))


def _is_bound_load(s):
    """True if `s` (a blinded "mnemonic op_str" line) is a plain memory load.

    Bound loads are pure reads: the atomic read-modify-write family
    (`ldadd`/`cas`/`swp`) both reads and writes and is not a bounds load.
    """
    if "[" not in s:
        return False
    n = s.split(" ", 1)[0]
    return isa_mnem.is_load(n) and not isa_mnem.is_atomic_rmw(n)


def kext(data, name):
    for fo, vm, nm in KF.fileset_entries(data):
        if nm == name:
            return KF.Kext(data, fo, vm, nm)
    return None


def blind(s):
    s = re.sub(r"\b[wx]\d+\b", "R", s)
    return BIGHEX.sub("0xA", s).strip()


def count_triples(added):
    """Count ANE-shaped check triples in a blinded added-instruction list.

    A triple is a bound load (any plain load of a memory operand) followed
    within 3 instructions by a compare (`cmp`/`subs`/`cmn`) and then within 3
    more by a conditional branch.
    """
    n = 0
    i = 0
    while i < len(added):
        if _is_bound_load(added[i]):
            for k in range(i + 1, min(i + 4, len(added))):
                if CMP.match(added[k]) and "," in added[k]:
                    for m in range(k + 1, min(k + 4, len(added))):
                        if BR.match(added[m]):
                            n += 1
                            break
                    break
        i += 1
    return n


def funcs(K):
    txt = None
    for seg, sect, a, sz, fo in K.sections:
        if sect == "__text":
            txt = (a, sz, fo)
            break
    if not txt:
        return {}
    tva, tsz, tfo = txt
    _, _, starts = funcstarts.decode(K.data, K.name)
    starts = sorted(set(starts))
    out = {}
    for i, st in enumerate(starts):
        en = starts[i + 1] if i + 1 < len(starts) else tva + tsz
        if en <= st or st < tva or en > tva + tsz:
            continue
        out[st] = [blind(f"{x.mnemonic} {x.op_str}") for x in
                   disasm_all(MD, K.data[tfo + (st - tva): tfo + (en - tva)], st)]
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="append", default=None)
    ap.add_argument("--min-ratio", type=float, default=0.6)
    ap.add_argument("--kext", default=None)
    ap.add_argument("--limit", type=int, default=80)
    args = ap.parse_args(argv)
    if kcimage is not None:
        kcimage.guard_pair(A_PATH, B_PATH)
    jsons = args.json or ["lab/kc/kext_delta_scan.json",
                          "lab/kc/kext_delta_scan_kernel.json"]
    da = open(A_PATH, "rb").read()
    db = open(B_PATH, "rb").read()
    cache = {}
    rows = []
    for jp in jsons:
        if not os.path.exists(jp):
            continue
        rep = json.load(open(jp))
        for nm, v in rep.items():
            if args.kext and args.kext not in nm:
                continue
            cands = [c for c in v["cand"] if c["nA"] and c["nB"]
                     and 0.4 <= c["nA"] / c["nB"] <= 2.5]
            if not cands:
                continue
            if nm not in cache:
                cache[nm] = (funcs(kext(da, nm)), funcs(kext(db, nm)))
            fa, fb = cache[nm]
            for c in cands:
                ia = fa.get(int(c["a_va"], 16))
                ib = fb.get(int(c["b_va"], 16))
                if not ia or not ib:
                    continue
                sm = difflib.SequenceMatcher(None, ia, ib, autojunk=False)
                ratio = sm.ratio()
                if ratio < args.min_ratio:
                    continue
                added = []
                for tag, i1, i2, j1, j2 in sm.get_opcodes():
                    if tag in ("insert", "replace"):
                        added += ib[j1:j2]
                # find check triples: bound-load ... cmp ... branch
                triples = count_triples(added)
                idx_store = any(
                    _is_indexed_store(s) for s in added)
                if triples:
                    rows.append((triples, ratio, nm, c, added, idx_store))
    rows.sort(key=lambda r: (-r[0], -r[1]))
    for triples, ratio, nm, c, added, idx_store in rows[:args.limit]:
        print(f"\n### [{nm}] A {c['a_va']} -> B {c['b_va']}  triples={triples} "
              f"ratio_blind={ratio:.3f} idx_store_added={idx_store}")
        for s in added:
            print(f"      + {s}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
