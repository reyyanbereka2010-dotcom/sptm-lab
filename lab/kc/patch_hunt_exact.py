#!/usr/bin/env python3
"""
[INPUT]: depends on kext_sections/get_section/canon_insns from lab/kc/kext_func_diff,
         on decode() from lab/kc/funcstarts (LC_FUNCTION_STARTS), and on
         find_fileset_entries from lab/kc/dart_kext_analyze.
[OUTPUT]: exports fingerprint_exact(), main(); writes a JSON ranking of kexts by
          how surgical their change is between two kernelcaches.
[POS]: exact-boundary replacement for lab/kc/patch_hunt.py. patch_hunt splits
       __text at every `bti c`, which over-splits builds whose compiler emits
       more landing pads; this variant splits at LC_FUNCTION_STARTS entries and
       falls back to the `bti c` scan only when that command is absent.

Why this exists. Measured on iPhone17,5 23E254 versus 24C5058a: `bti c`
occurrences rose 2.5x (70374 -> 177935) while `ret` rose 9% (47257 -> 51598)
and file size rose 8.6%. The `bti c` splitter therefore reported AppleSEPKeyStore
as 97 -> 727 functions, which is an artifact. Function boundaries from
LC_FUNCTION_STARTS are exact, so cross-major-version comparisons become
meaningful.

Usage:
  patch_hunt_exact.py <old.decompressed> <new.decompressed> [--out PATH]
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

from dart_kext_analyze import find_fileset_entries          # noqa: E402
from funcstarts import decode as decode_funcstarts          # noqa: E402
from kext_func_diff import canon_insns, get_section, kext_sections  # noqa: E402

# ARM64e `bti c`; defined here because lab/kext_func_diff.py shadows the
# lab/kc copy on sys.path and does not export the constant.
BTI_C = 0xD503245F


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def _bti_starts(text):
    """Fallback: offsets of every `bti c` in the text blob."""
    return [i for i in range(0, max(0, len(text) - 3), 4)
            if int.from_bytes(text[i:i + 4], "little") == BTI_C]


def _exact_starts(data, kext, taddr, text):
    """Function offsets inside `text` from LC_FUNCTION_STARTS, or None."""
    try:
        _nm, text_base, starts = decode_funcstarts(data, kext)
    except SystemExit:
        return None
    if text_base is None:
        return None
    offs = sorted({va - taddr for va in starts
                   if taddr <= va < taddr + len(text)})
    if len(offs) < 2:
        return None
    if offs[0] != 0:
        offs.insert(0, 0)
    return offs


def _split(text, offs):
    for k, i in enumerate(offs):
        end = offs[k + 1] if k + 1 < len(offs) else len(text)
        if end > i:
            yield i, text[i:end]


def fingerprint_exact(data, name):
    """Return (hashes, n_funcs, splitter) for one kext, or None."""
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
    splitter = "funcstarts"
    if not offs:
        offs = _bti_starts(text)
        splitter = "bti"
    hashes = []
    for _off, body in _split(text, offs):
        insns = canon_insns(body, taddr + _off, sections)
        hashes.append(hashlib.sha1("\n".join(insns).encode()).hexdigest())
    return hashes, len(text), splitter


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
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
        fo = fingerprint_exact(old, name)
        fn = fingerprint_exact(new, name)
        if not fo or not fn:
            rows.append({"kext": name, "status": "missing"})
            continue
        ho, so, spo = fo
        hn, sn, spn = fn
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
            "splitter_old": spo,
            "splitter_new": spn,
            "status": "ok",
        })

    ok = [r for r in rows if r["status"] == "ok"]
    big = [r for r in ok if r["funcs_old"] >= a.min_funcs]
    big.sort(key=lambda r: (-r["similarity"], r["changed_total"]))
    print(f"\n=== most SURGICAL changes ({len(ok)} kexts, "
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
