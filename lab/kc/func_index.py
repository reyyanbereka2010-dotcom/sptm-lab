#!/usr/bin/env python3
"""Static function index for the 24A446 / 24B119 iOS core kernels.

The crash classifier (`lab/classify_84495_crash.py`) needs one thing from the
static side: given a *static* address inside `com.apple.kernel`'s `__TEXT_EXEC`,
return the containing function's bounds and, when it can be established, its
name.

Names are scarce on the stripped iOS core kernel. `kdk_ios_names` transfers them
from the matching macOS 26.7.2 KDK by mnemonic-multiset key; that resolves the
24B119 (`B`) counterpart of the two 84495-plausible sites (`_ipc_port_dnnotify`,
`IOSKMapper::free`) but not their 24A446 (`A`) addresses. So the index also
carries the A->B pair from `cross_branch_patch_match.ios_align`, letting an A
address inherit the B-side name.

Build once (about 30 s), cached to `lab/tmp_work/a446_b119_func_index.json`.

    python3 lab/kc/func_index.py [--force]

Public API:
    load(force=False)                -> dict  (the cache)
    at(index, addr, side="a")        -> dict|None  {start,end,name,paired_b,...}
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

CACHE = os.path.join(ROOT, "lab/tmp_work/a446_b119_func_index.json")


def _build():
    import kdk_ios_names as KI
    import cross_branch_patch_match as CB

    bykey = KI.kdk_key_names()

    def name(key):
        v = bykey.get(key)
        return next(iter(v)) if v and len(v) == 1 else None

    a_funcs, b_funcs, _a_by_key, changed, _ins, _dele = CB.ios_align()
    # changed: A start -> B start
    b_name_by_addr = {st: (en, name(k)) for st, en, k, _n in b_funcs}
    a_rows = {}
    for st, en, k, _n in a_funcs:
        b = changed.get(st)
        b_entry = b_name_by_addr.get(b) if b is not None else None
        a_rows["%d" % st] = [en, name(k), b or 0,
                             (b_entry[1] if b_entry else None)]
    b_rows = {"%d" % st: [en, nm] for st, (en, nm) in b_name_by_addr.items()}

    # core-kernel text span (__TEXT_EXEC of com.apple.kernel)
    a_starts = sorted(int(x) for x in a_rows)
    lo = a_starts[0] if a_starts else 0
    hi = max(a_rows["%d" % s][0] for s in a_starts) if a_starts else 0
    return {
        "meta": {
            "kernel_a": "24A446", "kernel_b": "24B119",
            "text_lo": lo, "text_hi": hi,
            "n_a": len(a_rows), "n_b": len(b_rows),
            "n_a_named": sum(1 for v in a_rows.values() if v[1]),
            "n_b_named": sum(1 for v in b_rows.values() if v[1]),
        },
        "a": a_rows,
        "b": b_rows,
    }


def _load_raw(path):
    idx = json.load(open(path))
    for side in ("a", "b"):
        idx[side] = {int(k): v for k, v in idx[side].items()}
    return idx


def load(force=False):
    if force or not os.path.exists(CACHE):
        idx = _build()
        json.dump(idx, open(CACHE, "w"))
        return _load_raw(CACHE)
    return _load_raw(CACHE)


_STARTS = {}


def _starts(index, side):
    key = (id(index), side)
    if key not in _STARTS:
        _STARTS[key] = sorted(index[side].keys())
    return _STARTS[key]


def at(index, addr, side="a"):
    """Containing function for a static `addr`, or None if outside the core text."""
    import bisect
    starts = _starts(index, side)
    i = bisect.bisect_right(starts, addr) - 1
    if i < 0:
        return None
    start = starts[i]
    row = index[side][start]
    end = row[0]
    if addr >= end:
        return None
    name = row[1]
    paired_b = row[2] if side == "a" and len(row) > 2 else None
    paired_name = row[3] if side == "a" and len(row) > 3 else None
    return {
        "start": start, "end": end, "off": addr - start,
        "name": name, "paired_b": paired_b or None,
        "paired_name": paired_name,
    }


def label(index, addr, side="a"):
    """Prefer the function's own name, else the paired-B name, else None."""
    f = at(index, addr, side)
    if not f:
        return None, None
    return (f["name"] or f["paired_name"]), f


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    idx = load(force=args.force)
    m = idx["meta"]
    print("index: A=%s (%d funcs, %d named)  B=%s (%d funcs, %d named)"
          % (m["kernel_a"], m["n_a"], m["n_a_named"],
             m["kernel_b"], m["n_b"], m["n_b_named"]))
    print("core text: %#x-%#x" % (m["text_lo"], m["text_hi"]))
    for a in (0xfffffff00a215e24, 0xfffffff00aa064c4, 0xfffffff00a215050):
        nm, f = label(idx, a, "a")
        print("  %#x -> %-30s %s" % (a, nm, ("%#x-%#x +%#x" % (f["start"], f["end"], f["off"])) if f else "outside"))
    print("[cache %s]" % CACHE)


if __name__ == "__main__":
    main()
