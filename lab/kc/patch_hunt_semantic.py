#!/usr/bin/env python3
"""
[INPUT]: depends on kext_sections/get_section from lab/kc/kext_func_diff, on
         shape() from lab/kc/semdiff (address-blind normalisation), on
         _exact_starts/_split from lab/kc/patch_hunt_exact, and on
         find_fileset_entries from lab/kc/dart_kext_analyze.
[OUTPUT]: exports fingerprint_sem(), main(); writes a JSON ranking of kexts by
          semantic change between two kernelcaches.
[POS]: ranking layer for the version-diff hunt. patch_hunt_exact splits on exact
       LC_FUNCTION_STARTS boundaries but still folds branch targets, so code
       movement marks unchanged callers as changed (measured: com.apple.kernel
       0.1091 for a 0.05% size delta). This variant hashes semdiff's
       address-blind shape instead, so only real logic changes count.

Usage:
  patch_hunt_semantic.py <old.decompressed> <new.decompressed> [--out PATH]
                         [--min-funcs N] [--top N]
"""
import argparse
import hashlib
import json
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dart_kext_analyze import find_fileset_entries            # noqa: E402
from kext_func_diff import get_section, kext_sections         # noqa: E402
from patch_hunt_exact import _exact_starts, _split            # noqa: E402
from semdiff import shape                                     # noqa: E402


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def fingerprint_sem(data, name):
    """Return (hashes, text_len) for one kext using address-blind shapes."""
    try:
        _n, sections, _rng = kext_sections(data, name)
    except SystemExit:
        return None
    taddr, text = get_section(data, sections, "__TEXT_EXEC", "__text")
    if not text:
        taddr, text = get_section(data, sections, "__TEXT", "__text")
    if not text:
        return None
    offs = _exact_starts(data, name, taddr, text)
    if not offs:
        return None
    hashes = []
    for off, body in _split(text, offs):
        h, _insns = shape(body, taddr + off)
        hashes.append(h)
    return hashes, len(text)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("old")
    ap.add_argument("new")
    ap.add_argument("--out")
    ap.add_argument("--min-funcs", type=int, default=20)
    ap.add_argument("--top", type=int, default=30)
    a = ap.parse_args(argv)
    if kcimage is not None:
        kcimage.guard_pair(a.old, a.new)

    old = open(a.old, "rb").read()
    new = open(a.new, "rb").read()
    names = [e[2] for e in find_fileset_entries(old)]

    rows = []
    for i, name in enumerate(names):
        if i and i % 50 == 0:
            print(f"  ...{i}/{len(names)}", file=sys.stderr)
        fo = fingerprint_sem(old, name)
        fn = fingerprint_sem(new, name)
        if not fo or not fn:
            rows.append({"kext": name, "status": "missing"})
            continue
        ho, so = fo
        hn, sn = fn
        co, cn = Counter(ho), Counter(hn)
        only_old = sum((co - cn).values())
        only_new = sum((cn - co).values())
        identical = sum((co & cn).values())
        total = max(len(ho), len(hn)) or 1
        rows.append({
            "kext": name,
            "funcs_old": len(ho),
            "funcs_new": len(hn),
            "text_old": so,
            "text_new": sn,
            "byte_delta": sn - so,
            "identical": identical,
            "changed_old": only_old,
            "changed_new": only_new,
            "changed_total": only_old + only_new,
            "similarity": round(identical / total, 4),
            "status": "ok",
        })

    ok = [r for r in rows if r["status"] == "ok"]
    big = [r for r in ok if r["funcs_old"] >= a.min_funcs]
    big.sort(key=lambda r: (-r["similarity"], r["changed_total"]))
    print(f"\n=== semantic ranking ({len(ok)} kexts, "
          f"{len(big)} with >= {a.min_funcs} funcs) ===")
    print(f"{'similar':>8} {'chg':>6} {'old':>6} {'new':>6} {'dbytes':>8}  kext")
    for r in big[:a.top]:
        print(f"{r['similarity']:>8.4f} {r['changed_total']:>6} "
              f"{r['funcs_old']:>6} {r['funcs_new']:>6} "
              f"{r['byte_delta']:>8}  {r['kext']}")

    if a.out:
        with open(a.out, "w") as f:
            json.dump({"old": a.old, "new": a.new, "rows": rows}, f, indent=1)
        print(f"\nwritten: {a.out}")


if __name__ == "__main__":
    main()
