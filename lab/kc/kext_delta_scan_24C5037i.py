#!/usr/bin/env python3
"""Global 24A446 -> 24B119 kext guard-diff: find functions where the *fixed*
build (24B119) gained a bounds-style guard that 24A446 lacks.

Generalises ane_fix_diff.py (which did only AppleH11ANEInterface) to every
kext in the fileset. Both kernels are the same kext set (256 entries) but were
relinked, so raw bytes differ everywhere; the diff is on address-folded
mnemonic+operand signatures with an order-preserving alignment.

The signal we want: 24B119 added `cmp wX, wY` + `b.hs/lo/hi/ls/cs/cc`
(an unsigned bound) around an indexed memory access, or a `cbz/cbnz`/`brk`
that A lacks. That is the ANE-fix shape.

Usage:
  kext_delta_scan.py [--kext NAME] [--top N] [--min-added N] [--json OUT]
"""
__import__('sys').path.append(__import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.abspath(__file__))))
from arm64_sweep import disasm_all  # noqa: E402
import argparse
import difflib
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import capstone  # noqa: E402
import kcfileset as KF  # noqa: E402
import funcstarts  # noqa: E402

A_PATH = "/path/to/sptm-resources/lab/kc/kernel-24A446.decompressed"
B_PATH = "/path/to/sptm-resources/lab/kc/kernel-24C5037i.decompressed"

BIGHEX = re.compile(r"0x[0-9a-fA-F]{4,}")
# unconditional-flag guard style added by a fix
UBOUND = re.compile(r"^b\.(hi|lo|hs|ls|cs|cc)\b")
# tbz/tbnz are test-bit-and-branch guards: an added single-bit check (the
# ANE-fix / flag-gate shape) is a control-flow guard exactly like cbz. They
# were omitted here originally, which silently dropped tbz/tbnz-only fixes
# from every candidate list and from everything that reads this JSON
# (blinded_scan, guard_store_scan, crisp_fixes, guard_classify, kext_delta_3way).
ANYGUARD = re.compile(r"^(b\.(hi|lo|hs|ls|cs|cc|eq|ne|ge|gt|le|lt)|brk|cbz|cbnz|tbz|tbnz)\b")
# A lifetime / dead-flag fix commonly adds only a *state store* -- a byte or
# halfword write to a field of an object -- with no new branch, which the
# guard-only predicate cannot see.  Measured on the ground-truth corpus
# (results/scanner_eval_2026-11-10_fixed/corpus.json): the guard-only rule
# localizes 3/5 positives and misses both store-side CVE-2026-112477 fixes --
# `purge` (+`mov w8,#1; strb w8,[x20,#0xf1]`) and `purge_virtual`
# (+`strb wzr,[x20,#0xf0]`).  A flag store is a weaker fix signal than a
# bounds branch, so it is admitted only for small, near-identical functions.
STATE_STORE = re.compile(r"^(strb|sturb|sttrb|stlrb|strh|sturh|sttrh|stlrh)\b")
STORE_MAX_ADDS = 8
STORE_MIN_RATIO = 0.8
_BRACKET = re.compile(r"\[([^\]]*)\]")
_STACK_BASE = ("sp", "wsp", "xzr", "wzr")


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def state_store(s):
    """The added *state-flag* store in a normalized diff line, or None.

    Byte/halfword scalar store to a field of a register-held object (a flag,
    status or lifetime byte).  Stack slots and zero-register bases are
    excluded: those are spills or pointer clears, not flags.  The normalized
    line already has every 4+-digit immediate folded to `0xA`, which does not
    affect the base-register test.
    """
    if not STATE_STORE.match(s):
        return None
    m = _BRACKET.search(s)
    if not m:
        return None
    base = m.group(1).split(",")[0].strip()
    if base in _STACK_BASE:
        return None
    return s


MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
MD.detail = False
MD.skipdata = True


def kext_map(path):
    data = open(path, "rb").read()
    out = {}
    for fo, vm, nm in KF.fileset_entries(data):
        try:
            K = KF.Kext(data, fo, vm, nm)
        except Exception:
            continue
        txt = None
        for seg, sect, a, s, off in K.sections:
            if sect == "__text":
                txt = (a, s, off)
                break
        out[nm] = (data, txt)
    return out


def load_fns(data, txt, starts):
    tva, tsz, tfo = txt
    starts = sorted(starts)
    fns = []
    for i, st in enumerate(starts):
        end = starts[i + 1] if i + 1 < len(starts) else tva + tsz
        if end <= st or st < tva or end > tva + tsz:
            continue
        body = data[tfo + (st - tva): tfo + (end - tva)]
        norm, mne = [], []
        for ins in disasm_all(MD, body, st):
            op = BIGHEX.sub("0xA", ins.op_str)
            norm.append(f"{ins.mnemonic} {op}".strip())
            mne.append(ins.mnemonic)
        fns.append({"va": st, "norm": norm, "mne": tuple(mne),
                    "h": hash(tuple(norm))})
    return fns


def align(fa, fb):
    # Anchor on exact normalized-content hashes (unchanged functions), then pair
    # positionally inside changed runs. Far more discriminating than mnemonics.
    sm = difflib.SequenceMatcher(None, [f["h"] for f in fa],
                                 [f["h"] for f in fb], autojunk=False)
    pairs = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                pairs.append((i1 + k, j1 + k))
        elif tag == "replace":
            n = min(i2 - i1, j2 - j1)
            for k in range(n):
                pairs.append((i1 + k, j1 + k))
            rest_a = list(range(i1 + n, i2))
            rest_b = list(range(j1 + n, j2))
            for ia in rest_a:
                if not rest_b:
                    break
                jb = min(rest_b, key=lambda j: abs(len(fa[ia]["mne"]) - len(fb[j]["mne"])))
                rest_b.remove(jb)
                pairs.append((ia, jb))
    return pairs


def diff_one(fa, fb, min_added):
    """Return candidate records for one kext.

    A candidate is a changed function where the *fixed* build added at least
    `min_added` control-flow guards, **or** a small, near-identical change that
    adds a state-flag store (a store-side lifetime fix).  `signal` records
    which.  Store-only candidates carry an empty `added_guards`, so every
    guard-keyed consumer (blinded_scan, guard_store_scan, triage_bitguards, ...)
    skips them unchanged.
    """
    out = []
    pairs = align(fa, fb)
    for ia, ib in pairs:
        a, b = fa[ia], fb[ib]
        if a["norm"] == b["norm"]:
            continue
        sm = difflib.SequenceMatcher(None, a["norm"], b["norm"], autojunk=False)
        adds, dels = [], []
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag in ("insert", "replace"):
                adds += b["norm"][j1:j2]
            if tag in ("delete", "replace"):
                dels += a["norm"][i1:i2]
        added_ub = [s for s in adds if UBOUND.match(s)]
        added_guards = [s for s in adds if ANYGUARD.match(s)]
        added_store = [s for s in adds if state_store(s)]
        ratio = sm.ratio()
        is_guard = len(added_guards) >= min_added
        is_store = (bool(added_store) and len(adds) <= STORE_MAX_ADDS
                    and ratio >= STORE_MIN_RATIO)
        if not (is_guard or is_store):
            continue
        out.append({
            "a_va": f"{a['va']:#x}", "b_va": f"{b['va']:#x}",
            "nA": len(a["norm"]), "nB": len(b["norm"]), "ratio": round(ratio, 3),
            "added_ub": added_ub, "added_guards": added_guards,
            "added_store": added_store,
            "signal": ("guard+store" if (is_guard and is_store)
                       else ("guard" if is_guard else "store")),
        })
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--kext", default=None)
    ap.add_argument("--top", type=int, default=60)
    ap.add_argument("--min-added", type=int, default=1)
    ap.add_argument("--min-ratio", type=float, default=0.6)
    ap.add_argument("--exclude", default="com.apple.kernel")
    ap.add_argument("--json", default=None)
    args = ap.parse_args(argv)
    if kcimage is not None:
        kcimage.guard_pair(A_PATH, B_PATH)

    t0 = time.time()
    A = kext_map(A_PATH)
    B = kext_map(B_PATH)
    common = sorted(set(A) & set(B))
    if args.exclude:
        common = [n for n in common if n != args.exclude]
    if args.kext:
        common = [n for n in common if args.kext in n]
    print(f"kexts common: {len(common)} (loaded in {time.time()-t0:.1f}s)", flush=True)

    report = {}
    for nm in common:
        da, ta = A[nm]
        db, tb = B[nm]
        if not ta or not tb:
            continue
        try:
            _, _, sa = funcstarts.decode(da, nm)
            _, _, sb = funcstarts.decode(db, nm)
        except SystemExit:
            continue
        ts = time.time()
        fa = load_fns(da, ta, sa)
        fb = load_fns(db, tb, sb)
        cand = diff_one(fa, fb, args.min_added)
        report[nm] = {"nA": len(fa), "nB": len(fb), "cand": cand}
        nub = sum(len(c["added_ub"]) for c in cand)
        print(f"  {nm:68s} fnsA={len(fa):5d} fnsB={len(fb):5d} "
              f"cand={len(cand):3d} +ub={nub:3d} ({time.time()-ts:.1f}s)", flush=True)

    if args.json:
        json.dump(report, open(args.json, "w"))
        print("wrote", args.json)

    # aggregate ranking by added unsigned bounds
    rows = []
    for nm, r in report.items():
        for c in r["cand"]:
            if not c["added_ub"]:
                continue
            if c["ratio"] < args.min_ratio:
                continue
            if c["nA"] == 0 or c["nB"] == 0:
                continue
            rr = c["nA"] / c["nB"]
            if rr < 0.34 or rr > 3.0:
                continue
            rows.append((len(c["added_ub"]), nm, c))
    rows.sort(key=lambda t: (-t[0], t[2]["ratio"]))
    print(f"\n=== {len(rows)} candidate functions with newly-added unsigned bounds ===")
    for nub, nm, c in rows[:args.top]:
        print(f"\n{nm}  A {c['a_va']} -> B {c['b_va']}  +ub={nub} "
              f"ratio={c['ratio']} nA={c['nA']} nB={c['nB']}")
        for s in c["added_ub"][:8]:
            print(f"    + {s}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
