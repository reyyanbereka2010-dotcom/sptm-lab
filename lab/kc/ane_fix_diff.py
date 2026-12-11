#!/usr/bin/env python3
"""Order-aligned function diff for the ANE kext (24A446 vuln vs 24B119 fixed).

The earlier `kext_fix_diff.py` pairs functions by a *prologue prefix*, which is
unreliable: two unrelated functions can share the first N instructions, and the
real fixed twin can be missed. This tool instead exploits the fact that the two
kernels contain the *same* kext and the linker preserves function order: it
aligns the two ordered LC_FUNCTION_STARTS lists with a global sequence match on
each function's mnemonic signature, then diffs aligned pairs instruction by
instruction looking for bounds guards the fixed side gained.

Usage: ane_fix_diff.py [--top N] [--kext NAME]
"""
__import__('sys').path.append(__import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.abspath(__file__))))
from arm64_sweep import disasm_all  # noqa: E402
import argparse
import difflib
import os
import re
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import capstone  # noqa: E402
import funcstarts  # noqa: E402
import kext_func_diff as K  # noqa: E402

A_PATH = "kernel-24A446.decompressed"
B_PATH = "kernel-24B119.decompressed"
KEXT = "com.apple.driver.AppleH11ANEInterface"

BIGHEX = re.compile(r"0x[0-9a-fA-F]{4,}")
GUARD = re.compile(r"^(b\.(hi|lo|hs|ls|cc|cs|eq|ne|ge|gt|le|lt)|brk|cbz|cbnz|tbz|tbnz)\b")
MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
MD.detail = False


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def load(path, kext):
    data = open(path, "rb").read()
    nm, base, starts = funcstarts.decode(data, kext)
    _n, secs, _r = K.kext_sections(data, nm)
    txt = None
    for seg, sn, va, size, foff in secs:
        if sn == "__text":
            txt = (va, foff, size)
            break
    if txt is None:
        raise SystemExit(f"no __text in {kext}")
    tva, tfo, tsz = txt
    starts = sorted(starts)
    fns = []
    for i, st in enumerate(starts):
        end = starts[i + 1] if i + 1 < len(starts) else tva + tsz
        body = data[tfo + (st - tva): tfo + (end - tva)]
        norm, mne = [], []
        for ins in disasm_all(MD, body, st):
            op = BIGHEX.sub("0xA", ins.op_str)
            norm.append(f"{ins.mnemonic} {op}".strip())
            mne.append(ins.mnemonic)
        fns.append({"va": st, "norm": norm, "mne": tuple(mne)})
    return fns, tva, tsz


def guards(norm):
    return [s for s in norm if GUARD.match(s)]


def align(fa, fb):
    a = [f["mne"] for f in fa]
    b = [f["mne"] for f in fb]
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    pairs = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                pairs.append((i1 + k, j1 + k))
        elif tag == "replace":
            # pair positionally, then by length-similarity for the tail
            n = min(i2 - i1, j2 - j1)
            for k in range(n):
                pairs.append((i1 + k, j1 + k))
            rest_a = list(range(i1 + n, i2))
            rest_b = list(range(j1 + n, j2))
            used = set()
            for ia in rest_a:
                if not rest_b:
                    break
                jb = min(rest_b, key=lambda j: abs(len(fa[ia]["mne"]) - len(fb[j]["mne"])))
                rest_b.remove(jb)
                used.add(ia)
                pairs.append((ia, jb))
    return pairs


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=40)
    ap.add_argument("--kext", default=KEXT)
    ap.add_argument("--min-guards", type=int, default=1)
    ap.add_argument("--focus", default=None, help="A-side VA hex to report diff for")
    args = ap.parse_args(argv)
    if kcimage is not None:
        kcimage.guard_pair(A_PATH, B_PATH)

    fa, vaA, szA = load(A_PATH, args.kext)
    fb, vaB, szB = load(B_PATH, args.kext)
    print(f"{args.kext}: A {len(fa)} fns (va {vaA:#x} sz {szA:#x})  "
          f"B {len(fb)} fns (va {vaB:#x} sz {szB:#x})")
    delta = fb[0]["va"] - fa[0]["va"]
    print(f"first-fn delta (B-A) = {delta:+#x}\n")

    pairs = align(fa, fb)
    by_va = {f["va"]: i for i, f in enumerate(fa)}

    if args.focus:
        want = int(args.focus, 16) & 0xffffffffffffffff
        ia = by_va.get(want)
        if ia is None:
            print(f"focus VA {want:#x} is not a function start")
            return 1
        ibs = [jb for (a_, jb) in pairs if a_ == ia]
        if not ibs:
            print("focus function has no aligned twin")
            return 1
        a = fa[ia]; b = fb[ibs[0]]
        print(f"FOCUS A {a['va']:#x} -> B {b['va']:#x}  (nA={len(a['norm'])} nB={len(b['norm'])})")
        sm = difflib.SequenceMatcher(None, a["norm"], b["norm"], autojunk=False)
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == "equal":
                continue
            print(f"  {tag:8s} A[{i1}:{i2}] -> B[{j1}:{j2}]")
            for s in a["norm"][i1:i2][:12]:
                print(f"      - {s}")
            for s in b["norm"][j1:j2][:12]:
                print(f"      + {s}")
        return 0

    rows = []
    for ia, ib in pairs:
        a = fa[ia]; b = fb[ib]
        ga, gb = guards(a["norm"]), guards(b["norm"])
        gained = len(gb) - len(ga)
        if gained < args.min_guards:
            continue
        if a["norm"] == b["norm"]:
            continue
        sm = difflib.SequenceMatcher(None, a["norm"], b["norm"], autojunk=False)
        adds = []
        dels = []
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag in ("insert", "replace"):
                adds += b["norm"][j1:j2]
            if tag in ("delete", "replace"):
                dels += a["norm"][i1:i2]
        added_guards = [s for s in adds if GUARD.match(s)]
        if not added_guards:
            continue
        ratio = difflib.SequenceMatcher(None, a["norm"], b["norm"], autojunk=False).ratio()
        rows.append((len(added_guards), gained, ratio, a, b, added_guards, adds, dels))

    rows.sort(key=lambda t: (-t[0], t[2]))
    print(f"aligned pairs with newly-added guards: {len(rows)}\n")
    for nag, gained, ratio, a, b, ag, adds, dels in rows[: args.top]:
        print(f"A {a['va']:#x} -> B {b['va']:#x}  +guards={nag} Δguards={gained} "
              f"ratio={ratio:.3f} nA={len(a['norm'])} nB={len(b['norm'])}")
        for s in ag[:8]:
            print(f"      + {s}")
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
